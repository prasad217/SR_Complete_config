"""Durable, browser-session-owned projects and a configuration simulator."""
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from catalog import Problem
from configuration_platform import RESOURCE_SCHEMAS, canonical_json, digest, plan_configuration, snapshot_records
from configuration_workbook import read_configuration

APPROVAL_SECONDS = 1800
LEASE_SECONDS = 30
CONNECTOR_SECONDS = 90
RUNNING_STATES = ('RUNNING', 'PAUSED', 'RECONCILE_REQUIRED')

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY, owner TEXT NOT NULL, tenant TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS snapshots (
  project TEXT NOT NULL REFERENCES projects(id), revision INTEGER NOT NULL,
  records TEXT NOT NULL, fingerprint TEXT NOT NULL, captured_at INTEGER NOT NULL,
  PRIMARY KEY(project, revision)
);
CREATE TABLE IF NOT EXISTS snapshot_coverage (
  project TEXT NOT NULL, revision INTEGER NOT NULL, coverage TEXT NOT NULL,
  PRIMARY KEY(project, revision), FOREIGN KEY(project, revision) REFERENCES snapshots(project, revision)
);
CREATE TABLE IF NOT EXISTS targets (
  project TEXT NOT NULL REFERENCES projects(id), module TEXT NOT NULL, key TEXT NOT NULL,
  record_id TEXT NOT NULL, version TEXT NOT NULL, values_json TEXT NOT NULL,
  PRIMARY KEY(project,module,key,record_id,version)
);
CREATE TABLE IF NOT EXISTS plans (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id),
  revision INTEGER NOT NULL, fingerprint TEXT NOT NULL, content TEXT NOT NULL,
  state TEXT NOT NULL, next_step INTEGER NOT NULL DEFAULT 0, execution_revision INTEGER
);
CREATE INDEX IF NOT EXISTS plans_project ON plans(project);
CREATE TABLE IF NOT EXISTS approvals (
  plan TEXT PRIMARY KEY REFERENCES plans(id), owner TEXT NOT NULL, fingerprint TEXT NOT NULL,
  expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS operations (
  plan TEXT NOT NULL REFERENCES plans(id), step INTEGER NOT NULL,
  proposal TEXT NOT NULL, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
  expected_id TEXT, lease TEXT, leased_until INTEGER, verified_at INTEGER, observed_version TEXT,
  PRIMARY KEY(plan,step)
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id),
  plan TEXT REFERENCES plans(id), detail TEXT NOT NULL, at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS events_project ON events(project,id);
CREATE TABLE IF NOT EXISTS consultant_turns (
  id INTEGER PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id),
  message TEXT NOT NULL, reply TEXT NOT NULL, at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS consultant_turns_project ON consultant_turns(project,id);
CREATE TABLE IF NOT EXISTS environment_snapshots (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id), label TEXT NOT NULL,
  environment TEXT NOT NULL, kind TEXT NOT NULL, company TEXT, fingerprint TEXT NOT NULL,
  payload TEXT NOT NULL, captured_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS environment_snapshots_project ON environment_snapshots(project,captured_at);
CREATE TABLE IF NOT EXISTS connector_commands (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id), plan TEXT NOT NULL REFERENCES plans(id),
  connector_id TEXT NOT NULL, secret_hash TEXT NOT NULL, expires_at INTEGER NOT NULL,
  packet TEXT NOT NULL, claimed_at INTEGER
);
CREATE TABLE IF NOT EXISTS connector_batches (
  plan TEXT PRIMARY KEY REFERENCES plans(id), connector_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS connector_batch_operations (
  plan TEXT NOT NULL REFERENCES connector_batches(plan), step INTEGER NOT NULL,
  command TEXT UNIQUE NOT NULL REFERENCES connector_commands(id), receipt TEXT, effect TEXT,
  PRIMARY KEY(plan,step), FOREIGN KEY(plan,step) REFERENCES operations(plan,step)
);
CREATE TABLE IF NOT EXISTS pairings (
  project TEXT PRIMARY KEY REFERENCES projects(id),
  challenge_hash TEXT, expires_at INTEGER NOT NULL, connector_id TEXT
);
"""


class ConfigurationStore:
    def __init__(self, path, clock=time.time):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.clock = clock
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def transaction(self):
        with self.connect() as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                yield db

    def now(self):
        return int(self.clock())

    def audit_event(self, db, project, event, plan=None, **detail):
        db.execute('INSERT INTO events(project,plan,detail,at) VALUES(?,?,?,?)',
                   (project, plan, canonical_json({'event': event, **detail}), self.now()))

    def project(self, db, owner, pid):
        if not isinstance(pid, str):
            raise Problem('Select your configuration project.', 404, 'PROJECT_NOT_FOUND')
        row = db.execute('SELECT * FROM projects WHERE owner=? AND id=?', (owner, pid)).fetchone()
        if row is None:
            raise Problem('Configuration project was not found.', 404, 'PROJECT_NOT_FOUND')
        return row

    def plan(self, db, owner, bid):
        if not isinstance(bid, str):
            raise Problem('Select your configuration plan.', 404, 'PLAN_NOT_FOUND')
        row = db.execute('SELECT plans.*, projects.tenant, projects.revision AS current_revision '
                         'FROM plans JOIN projects ON plans.project=projects.id '
                         'WHERE projects.owner=? AND plans.id=?', (owner, bid)).fetchone()
        if row is None:
            raise Problem('Configuration plan was not found.', 404, 'PLAN_NOT_FOUND')
        return row

    def list_projects(self, owner):
        with self.connect() as db:
            rows = db.execute('SELECT id,name,tenant,revision FROM projects WHERE owner=? ORDER BY name,id', (owner,))
            return [dict(row) for row in rows]

    def create_project(self, owner, name):
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise Problem('Enter a project name up to 100 characters.', 422, 'INVALID_PROJECT')
        pid = secrets.token_hex(16)
        tenant = 'synthetic-' + secrets.token_hex(12)
        with self.transaction() as db:
            db.execute('INSERT INTO projects(id,owner,tenant,name) VALUES(?,?,?,?)', (pid, owner, tenant, name.strip()))
            self.write_snapshot(db, pid, 0, [])
            self.audit_event(db, pid, 'PROJECT_CREATED')
        return {'id': pid, 'name': name.strip(), 'tenant': tenant, 'revision': 0}

    def record_rows(self, db, pid):
        rows = db.execute('SELECT module,key,record_id,values_json FROM targets WHERE project=? '
                          'ORDER BY module,key,record_id,version', (pid,))
        return [{'module': row['module'], 'key': row['key'], 'record_id': row['record_id'],
                 'values': json.loads(row['values_json'])} for row in rows]

    def snapshot_coverage(self, db, pid, revision=None):
        maximum_revision = revision if revision is not None else 2**63 - 1
        entry = db.execute('SELECT coverage FROM snapshot_coverage WHERE project=? AND revision<=? '
                           'ORDER BY revision DESC LIMIT 1', (pid, maximum_revision)).fetchone()
        return json.loads(entry['coverage']) if entry else {
            'source': 'legacy_synthetic_fixture', 'complete_modules': sorted(RESOURCE_SCHEMAS),
        }

    def write_snapshot(self, db, pid, revision, rows, coverage=None):
        if coverage is None:
            coverage = self.snapshot_coverage(db, pid) if revision else {
                'source': 'synthetic_fixture', 'complete_modules': sorted(RESOURCE_SCHEMAS),
            }
        checksum = digest({'records': rows, 'coverage': coverage})
        db.execute('INSERT INTO snapshots VALUES(?,?,?,?,?)',
                   (pid, revision, canonical_json(rows), checksum, self.now()))
        db.execute('INSERT INTO snapshot_coverage VALUES(?,?,?)', (pid, revision, canonical_json(coverage)))
        return checksum

    def replace_snapshot(self, owner, pid, raw, revision):
        coverage = {'source': 'synthetic_fixture', 'complete_modules': sorted(RESOURCE_SCHEMAS)}
        if isinstance(raw, dict):
            modules = raw.get('complete_modules', [])
            if (not isinstance(modules, list) or len(modules) > len(RESOURCE_SCHEMAS) or
                    any(not isinstance(module, str) or module not in RESOURCE_SCHEMAS for module in modules)):
                raise Problem('Identify only reviewed complete configuration modules.', 422, 'INVALID_SNAPSHOT')
            coverage = {'source': 'reviewed_import', 'complete_modules': sorted(set(modules))}
            raw = raw.get('records')
        observed = snapshot_records(raw)
        with self.transaction() as db:
            project = self.project(db, owner, pid)
            if type(revision) is not int or revision != project['revision']:
                raise Problem('Refresh the project to see its latest revision.', 409, 'DRIFT')
            if self.active_plan(db, pid):
                raise Problem('Resolve the active plan before replacing the snapshot.', 409, 'ACTIVE_PLAN')
            db.execute('DELETE FROM targets WHERE project=?', (pid,))
            db.executemany('INSERT OR IGNORE INTO targets VALUES(?,?,?,?,?,?)',
                           [(pid, row.key.module, row.key.key, row.record_id, row.version,
                             canonical_json(row.values)) for row in observed])
            current = revision + 1
            db.execute('UPDATE projects SET revision=? WHERE id=?', (current, pid))
            checksum = self.write_snapshot(db, pid, current, self.record_rows(db, pid), coverage)
            self.audit_event(db, pid, 'SNAPSHOT_REPLACED', revision=current, fingerprint=checksum)
        return {'revision': current, 'fingerprint': checksum, 'count': len(observed), 'coverage': coverage}

    def active_plan(self, db, pid):
        return db.execute("SELECT id FROM plans WHERE project=? AND state IN (?,?,?)",
                          (pid, *RUNNING_STATES)).fetchone()

    def create_plan(self, owner, pid, upload, mode):
        desired, source = read_configuration(upload)
        return self.prepare_desired(owner, pid, desired, source, mode)

    def prepare_desired(self, owner, pid, desired, source, mode, expected_revision=None):
        with self.transaction() as db:
            project = self.project(db, owner, pid)
            if expected_revision is not None and expected_revision != project['revision']:
                raise Problem('The target changed during planning. Compare again.', 409, 'STALE_PLAN')
            if self.active_plan(db, pid):
                raise Problem('Finish or stop the active plan before planning again.', 409, 'ACTIVE_PLAN')
            coverage = self.snapshot_coverage(db, pid)
            observed = snapshot_records(self.record_rows(db, pid))
            content = plan_configuration(desired, observed, set(coverage['complete_modules']), mode)
            for saved in db.execute("SELECT id,fingerprint,content FROM plans WHERE project=? AND revision=? "
                                    "AND state IN ('DRAFT','APPROVED') ORDER BY rowid DESC",
                                    (pid, project['revision'])):
                previous = json.loads(saved['content'])
                if (previous.get('source') == source and previous.get('mode') == content['mode'] and
                        previous.get('proposals') == content['proposals']):
                    return {**previous, 'fingerprint': saved['fingerprint'], 'reused': True}
            bid = secrets.token_hex(16)
            content.update(project=pid, plan=bid, tenant=project['tenant'], revision=project['revision'],
                           source=source, coverage=coverage, environment='offline_simulator')
            fingerprint = digest(content)
            db.execute('INSERT INTO plans(id,project,revision,fingerprint,content,state) VALUES(?,?,?,?,?,?)',
                       (bid, pid, project['revision'], fingerprint, canonical_json(content), 'DRAFT'))
            work = [proposal for proposal in content['proposals'] if proposal['executable']]
            db.executemany('INSERT INTO operations(plan,step,proposal,fingerprint,state) VALUES(?,?,?,?,?)',
                           [(bid, index, canonical_json(row), digest(row), 'PENDING') for index, row in enumerate(work)])
            self.audit_event(db, pid, 'PLAN_CREATED', bid, fingerprint=fingerprint, executable=len(work))
        return {'plan': bid, 'fingerprint': fingerprint, **content}

    def consultant_history(self, owner, pid):
        with self.connect() as db:
            self.project(db, owner, pid)
            rows = list(db.execute('SELECT message,reply FROM consultant_turns WHERE project=? '
                                   'ORDER BY id DESC LIMIT 20', (pid,)))
            return [{'message': row['message'], 'reply': json.loads(row['reply'])} for row in reversed(rows)]

    def current_snapshot(self, owner, pid):
        with self.connect() as db:
            db.execute('BEGIN')
            project = self.project(db, owner, pid)
            return {'revision': project['revision'], 'tenant': project['tenant'],
                    'coverage': self.snapshot_coverage(db, pid), 'records': self.record_rows(db, pid)}

    def remember_consultation(self, owner, pid, message, reply):
        with self.transaction() as db:
            self.project(db, owner, pid)
            db.execute('INSERT INTO consultant_turns(project,message,reply,at) VALUES(?,?,?,?)',
                       (pid, message, canonical_json(reply), self.now()))

    def save_environment_snapshot(self, owner, pid, label, environment, kind, company, payload):
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 100:
            raise Problem('Enter a snapshot label up to 100 characters.', 422, 'INVALID_SNAPSHOT')
        if environment not in ('source', 'target', 'dev', 'qa', 'production', 'historical', 'synthetic'):
            raise Problem('Select a snapshot environment.', 422, 'INVALID_SNAPSHOT')
        sid = secrets.token_hex(16)
        checksum = digest(payload)
        with self.transaction() as db:
            self.project(db, owner, pid)
            db.execute('INSERT INTO environment_snapshots VALUES(?,?,?,?,?,?,?,?,?)',
                       (sid, pid, label.strip(), environment, kind, company, checksum,
                        canonical_json(payload), self.now()))
            self.audit_event(db, pid, 'ENVIRONMENT_SNAPSHOT_CAPTURED', snapshot=sid,
                             environment=environment, kind=kind, fingerprint=checksum)
        return {'id': sid, 'label': label.strip(), 'kind': kind, 'fingerprint': checksum}

    def environment_snapshots(self, owner, pid, snapshot=None):
        with self.connect() as db:
            self.project(db, owner, pid)
            if snapshot is None:
                return [dict(row) for row in db.execute(
                    'SELECT id,label,environment,kind,company,fingerprint,captured_at '
                    'FROM environment_snapshots WHERE project=? ORDER BY rowid DESC LIMIT 100', (pid,))]
            if not isinstance(snapshot, str):
                raise Problem('Choose a saved snapshot.', 404, 'SNAPSHOT_NOT_FOUND')
            row = db.execute('SELECT * FROM environment_snapshots WHERE project=? AND id=?', (pid, snapshot)).fetchone()
            if row is None:
                raise Problem('Snapshot not found in this project.', 404, 'SNAPSHOT_NOT_FOUND')
            entry = dict(row)
            entry['payload'] = json.loads(entry['payload'])
            return entry

    def detail(self, db, plan):
        rows = db.execute('SELECT state,COUNT(*) AS count FROM operations WHERE plan=? GROUP BY state', (plan['id'],))
        approval = db.execute('SELECT expires_at FROM approvals WHERE plan=?', (plan['id'],)).fetchone()
        item = self.current_op(db, plan)
        lease_expires_at = item['leased_until'] if item and item['state'] == 'SAVE_INTENT' else None
        batch = self.connector_batch(db, plan['id'])
        effects = db.execute('SELECT effect,COUNT(*) AS count FROM connector_batch_operations '
                             'WHERE plan=? AND effect IS NOT NULL GROUP BY effect', (plan['id'],))
        return {'plan': plan['id'], 'project': plan['project'], 'tenant': plan['tenant'],
                'execution_method': 'connector' if batch else 'simulator',
                'connector_id': batch['connector_id'] if batch else None,
                'connector_effects': {row['effect']: row['count'] for row in effects},
                'fingerprint': plan['fingerprint'], 'state': plan['state'], 'next_step': plan['next_step'],
                'revision': plan['current_revision'], 'results': {row['state']: row['count'] for row in rows},
                'approval_expires_at': approval['expires_at'] if approval else None,
                'lease_expires_at': lease_expires_at}

    def inspect(self, owner, bid, include_content=False):
        with self.connect() as db:
            db.execute('BEGIN')
            row = self.plan(db, owner, bid)
            output = self.detail(db, row)
            if include_content:
                output['content'] = json.loads(row['content'])
            return output

    def history(self, owner, pid):
        with self.connect() as db:
            project = self.project(db, owner, pid)
            rows = db.execute('SELECT id,state,revision,fingerprint FROM plans WHERE project=? '
                              'ORDER BY rowid DESC LIMIT 100', (pid,))
            return {'project': pid, 'tenant': project['tenant'], 'revision': project['revision'],
                    'plans': [dict(row) for row in rows], 'connector_id': self.paired_connector(db, pid),
                    'coverage': self.snapshot_coverage(db, pid)}

    def check_plan(self, db, plan):
        try:
            content = json.loads(plan['content'])
            expected = [row for row in content['proposals'] if row['executable']]
            actual = list(db.execute('SELECT step,fingerprint,proposal FROM operations WHERE plan=? ORDER BY step',
                                     (plan['id'],)))
            valid = (digest(content) == plan['fingerprint'] and len(actual) == len(expected) and
                     all(row['step'] == index and row['fingerprint'] == digest(proposal) and
                         row['proposal'] == canonical_json(proposal)
                         for index, (row, proposal) in enumerate(zip(actual, expected))))
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            raise Problem('Plan integrity check failed. Prepare a fresh plan.', 409, 'TAMPERED_PLAN')
        return content

    def approve(self, owner, bid, fingerprint, tenant):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            if tenant != plan['tenant'] or fingerprint != plan['fingerprint']:
                raise Problem('The tenant or fingerprint differs from the reviewed plan.', 409, 'PLAN_MISMATCH')
            if plan['state'] not in {'DRAFT', 'APPROVED'} or plan['revision'] != plan['current_revision']:
                raise Problem('The plan has changed or its snapshot has expired.', 409, 'DRIFT')
            content = self.check_plan(db, plan)
            if (content['source']['issues'] or content['summary'].get('MANUAL_REVIEW') or
                    not any(row['executable'] for row in content['proposals'])):
                raise Problem('Resolve every review issue before approving a batch with executable proposals.',
                              422, 'REVIEW_REQUIRED')
            db.execute('INSERT OR REPLACE INTO approvals VALUES(?,?,?,?)',
                       (bid, owner, fingerprint, self.now() + APPROVAL_SECONDS))
            db.execute("UPDATE plans SET state='APPROVED' WHERE id=?", (bid,))
            self.audit_event(db, plan['project'], 'PLAN_APPROVED', bid, fingerprint=fingerprint)
            return self.detail(db, self.plan(db, owner, bid))

    def authorize_execution(self, db, owner, plan, revision):
        if revision != plan['current_revision']:
            raise Problem('Project configuration changed after planning.', 409, 'DRIFT')
        approval = db.execute('SELECT * FROM approvals WHERE plan=?', (plan['id'],)).fetchone()
        if (not approval or approval['owner'] != owner or approval['fingerprint'] != plan['fingerprint'] or
                approval['expires_at'] <= self.now()):
            raise Problem('This batch approval has expired or does not match the plan.', 409, 'STALE_APPROVAL')

    def control(self, owner, bid, action):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            state = plan['state']
            pid = plan['project']
            if action == 'start' and state == 'APPROVED':
                self.authorize_execution(db, owner, plan, plan['revision'])
                self.check_plan(db, plan)
                self.activate_plan(db, plan)
            elif action == 'pause' and state == 'RUNNING':
                db.execute("UPDATE plans SET state='PAUSED' WHERE id=?", (bid,))
            elif action == 'resume' and state == 'PAUSED':
                self.authorize_execution(db, owner, plan, plan['execution_revision'])
                db.execute("UPDATE plans SET state='RUNNING' WHERE id=?", (bid,))
            elif action == 'renew' and state == 'PAUSED':
                if plan['execution_revision'] != plan['current_revision']:
                    raise Problem('The synthetic tenant changed. Prepare a new plan.', 409, 'DRIFT')
                self.check_plan(db, plan)
                db.execute('UPDATE approvals SET expires_at=? WHERE plan=? AND owner=? AND fingerprint=?',
                           (self.now() + APPROVAL_SECONDS, bid, owner, plan['fingerprint']))
            elif action == 'stop' and state in {'DRAFT', 'APPROVED', 'PAUSED', 'RUNNING'}:
                pending = self.connector_operation(db, bid, plan['next_step'])
                if pending and pending['claimed_at'] is None:
                    db.execute('UPDATE connector_commands SET expires_at=0 WHERE id=?', (pending['id'],))
                    db.execute("UPDATE operations SET state='CANCELED_UNCLAIMED' WHERE plan=? AND step=? "
                               "AND state='SAVE_INTENT'", (bid, plan['next_step']))
                if self.in_flight(db, bid):
                    raise Problem('Verify the in-flight operation before stopping.', 409, 'RECONCILIATION_REQUIRED')
                db.execute("UPDATE plans SET state='STOPPED' WHERE id=?", (bid,))
                self.capture_execution_snapshot(db, plan)
            else:
                raise Problem('This plan cannot perform that transition.', 409, 'INVALID_TRANSITION')
            self.audit_event(db, pid, 'PLAN_' + action.upper(), bid)
            return self.detail(db, self.plan(db, owner, bid))

    def activate_plan(self, db, plan):
        pid = plan['project']
        if self.active_plan(db, pid):
            raise Problem('This project already has an active plan.', 409, 'ACTIVE_PLAN')
        revision = plan['current_revision'] + 1
        db.execute('UPDATE projects SET revision=? WHERE id=?', (revision, pid))
        db.execute("UPDATE plans SET state='RUNNING',execution_revision=? WHERE id=?", (revision, plan['id']))

    def in_flight(self, db, bid):
        return db.execute("SELECT 1 FROM operations WHERE plan=? AND state IN ('SAVE_INTENT','RECONCILE_REQUIRED')",
                          (bid,)).fetchone()

    def capture_execution_snapshot(self, db, plan):
        if plan['execution_revision'] is not None:
            self.write_snapshot(db, plan['project'], plan['execution_revision'], self.record_rows(db, plan['project']))

    def current_op(self, db, plan):
        return db.execute('SELECT * FROM operations WHERE plan=? AND step=?',
                          (plan['id'], plan['next_step'])).fetchone()

    def targets(self, db, pid, resource):
        return list(db.execute('SELECT record_id,version,values_json FROM targets WHERE project=? AND module=? AND key=?',
                               (pid, resource['module'], resource['key'])))

    def before_matches(self, rows, before):
        if before is None:
            return not rows
        return len(rows) == 1 and (rows[0]['record_id'], rows[0]['version']) == (before['record_id'], before['version'])

    def claim(self, owner, bid):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            if self.connector_batch(db, bid):
                raise Problem('Resume this batch through its paired connector.', 409, 'CONNECTOR_REQUIRED')
            if plan['state'] != 'RUNNING':
                return None
            self.authorize_execution(db, owner, plan, plan['execution_revision'])
            item = self.current_op(db, plan)
            if item is None or item['state'] != 'PENDING':
                return None
            proposal = self.read_proposal(item)
            before = proposal['before']
            if not self.before_matches(self.targets(db, plan['project'], proposal['resource']), before):
                db.execute("UPDATE plans SET state='PAUSED' WHERE id=?", (bid,))
                self.audit_event(db, plan['project'], 'DRIFT_DETECTED', bid, step=item['step'])
                return None
            record_id = before['record_id'] if before else 'sim-' + secrets.token_hex(16)
            lease = secrets.token_urlsafe(24)
            db.execute("UPDATE operations SET state='SAVE_INTENT',expected_id=?,lease=?,leased_until=? WHERE plan=? AND step=?",
                       (record_id, lease, self.now() + LEASE_SECONDS, bid, item['step']))
            self.audit_event(db, plan['project'], 'SAVE_INTENT', bid, step=item['step'], expected_id=record_id)
            return lease

    def read_proposal(self, item):
        proposal = json.loads(item['proposal'])
        if digest(proposal) != item['fingerprint'] or not proposal['executable']:
            raise Problem('Operation integrity check failed.', 409, 'TAMPERED_PLAN')
        return proposal

    def apply_simulated(self, owner, bid, lease):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            if self.connector_batch(db, bid):
                raise Problem('Resume this batch through its paired connector.', 409, 'CONNECTOR_REQUIRED')
            item = self.current_op(db, plan)
            if (plan['state'] != 'RUNNING' or item is None or item['state'] != 'SAVE_INTENT' or not lease or
                    lease != item['lease'] or item['leased_until'] <= self.now()):
                return False
            self.authorize_execution(db, owner, plan, plan['execution_revision'])
            proposal = self.read_proposal(item)
            resource = proposal['resource']
            pid, module, key = plan['project'], resource['module'], resource['key']
            observed = self.targets(db, pid, resource)
            if not self.before_matches(observed, proposal['before']):
                return False
            for dep in proposal['dependencies']:
                if len(self.targets(db, pid, dep)) != 1:
                    return False
            values = proposal['proposed']
            record_id = item['expected_id']
            version = digest([record_id, values])
            db.execute('DELETE FROM targets WHERE project=? AND module=? AND key=? AND record_id=?',
                       (pid, module, key, record_id))
            db.execute('INSERT INTO targets VALUES(?,?,?,?,?,?)', (pid, module, key, record_id, version, canonical_json(values)))
            return True

    def verify(self, owner, bid, lease=None):
        """A fresh transaction reads the simulator. This method never applies or retries a write."""
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            if self.connector_batch(db, bid):
                raise Problem('Resume this batch through its paired connector.', 409, 'CONNECTOR_REQUIRED')
            item = self.current_op(db, plan)
            if item is None or item['state'] not in {'SAVE_INTENT', 'RECONCILE_REQUIRED'}:
                return self.detail(db, plan)
            if item['leased_until'] > self.now() and (lease is None or lease != item['lease']):
                raise Problem('The current write lease has not expired.', 409, 'LEASE_ACTIVE')
            proposal = self.read_proposal(item)
            records = self.targets(db, plan['project'], proposal['resource'])
            expected = digest([item['expected_id'], proposal['proposed']])
            if (len(records) == 1 and records[0]['record_id'] == item['expected_id'] and
                    records[0]['version'] == expected and records[0]['values_json'] == canonical_json(proposal['proposed'])):
                self.finish_step(db, plan, item, 'VERIFIED', version=expected)
            else:
                db.execute("UPDATE operations SET state='RECONCILE_REQUIRED' WHERE plan=? AND step=?",
                           (bid, item['step']))
                db.execute("UPDATE plans SET state='RECONCILE_REQUIRED' WHERE id=?", (bid,))
                if item['state'] != 'RECONCILE_REQUIRED':
                    self.audit_event(db, plan['project'], 'READBACK_UNCONFIRMED', bid, step=item['step'])
            return self.detail(db, self.plan(db, owner, bid))

    def finish_step(self, db, plan, item, state, version=None):
        bid = plan['id']
        db.execute('UPDATE operations SET state=?, verified_at=?, observed_version=?,lease=NULL WHERE plan=? AND step=?',
                   (state, self.now() if version else None, version, bid, item['step']))
        next_step = item['step'] + 1
        remaining = db.execute('SELECT 1 FROM operations WHERE plan=? AND step=?', (bid, next_step)).fetchone()
        if remaining:
            next_state = 'PAUSED' if plan['state'] != 'RUNNING' or state != 'VERIFIED' else 'RUNNING'
        else:
            unverified = db.execute("SELECT 1 FROM operations WHERE plan=? AND state<>'VERIFIED'", (bid,)).fetchone()
            next_state = 'COMPLETED_WITH_UNCONFIRMED' if unverified else 'COMPLETED'
            self.capture_execution_snapshot(db, plan)
        db.execute('UPDATE plans SET next_step=?, state=? WHERE id=?', (next_step, next_state, bid))
        self.audit_event(db, plan['project'], state, bid, step=item['step'], observed_version=version)

    def skip(self, owner, bid, fingerprint):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            item = self.current_op(db, plan)
            if (fingerprint != plan['fingerprint'] or item is None or
                    item['state'] != 'RECONCILE_REQUIRED' or item['leased_until'] > self.now()):
                raise Problem('An expired, unconfirmed operation and the reviewed fingerprint are required.',
                              409, 'RECONCILIATION_REQUIRED')
            self.finish_step(db, plan, item, 'SKIPPED_UNCONFIRMED')
            # A dependent row must never rely on an operation whose result is unknown.
            db.execute("UPDATE plans SET state='STOPPED' WHERE id=? AND state='PAUSED'", (bid,))
            if self.plan(db, owner, bid)['state'] == 'STOPPED':
                self.capture_execution_snapshot(db, plan)
            return self.detail(db, self.plan(db, owner, bid))

    def step(self, owner, bid, limit=1):
        if type(limit) is not int or not 1 <= limit <= 25:
            raise Problem('Execute 1 to 25 synthetic operations per request.', 422, 'INVALID_LIMIT')
        for _ in range(limit):
            lease = self.claim(owner, bid)
            if not lease:
                break
            self.apply_simulated(owner, bid, lease)
            status = self.verify(owner, bid, lease)
            if status['state'] != 'RUNNING':
                break
        return self.inspect(owner, bid)

    def audit(self, owner, pid, after=0):
        if type(after) is not int or after < 0:
            raise Problem('Invalid audit cursor.', 422, 'INVALID_CURSOR')
        with self.connect() as db:
            self.project(db, owner, pid)
            rows = db.execute('SELECT * FROM events WHERE project=? AND id>? ORDER BY id LIMIT 250', (pid, after))
            return [{'id': row['id'], 'plan': row['plan'], 'at': row['at'], **json.loads(row['detail'])} for row in rows]

    def pair(self, owner, pid, connector_id=None, challenge=None):
        with self.transaction() as db:
            project = self.project(db, owner, pid)
            if connector_id is None and challenge is None:
                issued = secrets.token_urlsafe(32)
                db.execute('INSERT INTO pairings VALUES(?,?,?,NULL) ON CONFLICT(project) DO UPDATE SET '
                           'challenge_hash=excluded.challenge_hash,expires_at=excluded.expires_at',
                           (pid, digest(issued), self.now() + 120))
                return {'project': pid, 'tenant': project['tenant'], 'challenge': issued, 'version': 1}
            entry = db.execute('SELECT * FROM pairings WHERE project=?', (pid,)).fetchone()
            if (not entry or not isinstance(challenge, str) or len(challenge) > 128 or
                    not isinstance(connector_id, str) or len(connector_id) != 32 or
                    any(ch not in 'abcdefghijklmnop' for ch in connector_id) or
                    entry['expires_at'] <= self.now() or digest(challenge) != entry['challenge_hash']):
                raise Problem('Connector pairing expired or is invalid. Pair again.', 409, 'PAIRING_INVALID')
            active = self.active_plan(db, pid)
            batch = self.connector_batch(db, active['id']) if active else None
            if batch and batch['connector_id'] != connector_id:
                raise Problem('Finish or stop the existing batch before changing connectors.', 409, 'ACTIVE_PLAN')
            db.execute('UPDATE pairings SET connector_id=?,challenge_hash=NULL WHERE project=?', (connector_id, pid))
            if entry['connector_id'] != connector_id:
                self.audit_event(db, pid, 'CONNECTOR_PAIRED')
            return {'paired': True, 'project': pid, 'tenant': project['tenant'], 'version': 1}


    def revoke_connector(self, owner, pid):
        with self.transaction() as db:
            self.project(db, owner, pid)
            active = self.active_plan(db, pid)
            if active and self.connector_batch(db, active['id']):
                raise Problem('Complete or stop the connector batch before disconnecting it.', 409, 'ACTIVE_PLAN')
            if db.execute('DELETE FROM pairings WHERE project=?', (pid,)).rowcount:
                db.execute('UPDATE connector_commands SET expires_at=0 WHERE project=? AND claimed_at IS NULL', (pid,))
                self.audit_event(db, pid, 'CONNECTOR_REVOKED')
            return {'project': pid, 'paired': False}

    def issue_connector_command(self, owner, bid, index, connector_id):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            if plan['state'] != 'APPROVED' or type(index) is not int:
                raise Problem('Approve a question creation plan before dispatching a connector test.', 409, 'APPROVAL_REQUIRED')
            self.authorize_execution(db, owner, plan, plan['revision'])
            content = self.check_plan(db, plan)
            pairing = db.execute('SELECT connector_id FROM pairings WHERE project=?', (plan['project'],)).fetchone()
            if not pairing or not connector_id or pairing['connector_id'] != connector_id:
                raise Problem('Pair this connector with the current project.', 409, 'PAIRING_REQUIRED')
            proposal = next((row for row in content['proposals'] if row['index'] == index), None)
            if not proposal or proposal['action'] != 'CREATE_MISSING' or proposal['resource']['module'] not in {
                    'screening_question', 'job_specific_question'}:
                raise Problem('Connector testing supports new synthetic question records.', 422, 'UNSUPPORTED_ADAPTER')
            packet = {'version': 1, 'command': secrets.token_hex(16), 'project': plan['project'],
                      'tenant': plan['tenant'], 'plan': bid, 'fingerprint': plan['fingerprint'],
                      'resource': proposal['resource'], 'values': proposal['proposed'],
                      'expires': self.now() + 90}
            secret = secrets.token_urlsafe(32)
            db.execute('INSERT INTO connector_commands VALUES(?,?,?,?,?,?,?,NULL)',
                       (packet['command'], plan['project'], bid, connector_id, digest(secret), packet['expires'],
                        canonical_json(packet)))
            self.audit_event(db, plan['project'], 'CONNECTOR_COMMAND_ISSUED', bid, command=packet['command'])
            return {'command': packet['command'], 'secret': secret}

    def claim_connector_command(self, command, secret, connector_id):
        if not all(isinstance(value, str) and 0 < len(value) <= 128 for value in (command, secret, connector_id)):
            raise Problem('Invalid connector command.', 403, 'INVALID_CONNECTOR_COMMAND')
        with self.transaction() as db:
            row = db.execute('SELECT * FROM connector_commands WHERE id=? AND connector_id=?',
                             (command, connector_id)).fetchone()
            if (not row or row['expires_at'] <= self.now() or
                    not secrets.compare_digest(row['secret_hash'], digest(secret))):
                raise Problem('Invalid or expired connector command.', 403, 'INVALID_CONNECTOR_COMMAND')
            project = db.execute('SELECT owner FROM projects WHERE id=?', (row['project'],)).fetchone()
            plan = self.plan(db, project['owner'], row['plan'])
            pairing = db.execute('SELECT connector_id FROM pairings WHERE project=?', (row['project'],)).fetchone()
            dispatch = db.execute('SELECT step FROM connector_batch_operations WHERE command=?', (command,)).fetchone()
            wanted = 'RUNNING' if dispatch else 'APPROVED'
            if (plan['state'] != wanted or not pairing or pairing['connector_id'] != connector_id or
                    (dispatch and dispatch['step'] != plan['next_step'])):
                raise Problem('Connector authorization is no longer current.', 409, 'STALE_APPROVAL')
            revision = plan['execution_revision'] if dispatch else plan['revision']
            self.authorize_execution(db, project['owner'], plan, revision)
            if row['claimed_at'] is None:
                db.execute('UPDATE connector_commands SET claimed_at=? WHERE id=?', (self.now(), command))
                self.audit_event(db, plan['project'], 'CONNECTOR_COMMAND_AUTHORIZED', plan['id'], command=command)
            return json.loads(row['packet'])

    def connector_receipt(self, owner, pid, receipt):
        if not isinstance(receipt, dict) or not isinstance(receipt.get('command'), str):
            raise Problem('Invalid connector receipt.', 422, 'INVALID_RECEIPT')
        command, state = receipt['command'], receipt.get('state')
        if type(state) is not str or state not in ('VERIFIED', 'DUPLICATE', 'RECONCILE_REQUIRED'):
            raise Problem('The connector has no confirmed result for that command.', 422, 'INVALID_RECEIPT')
        if state == 'VERIFIED' and receipt.get('record') != 'ext-' + command:
            raise Problem('The connector receipt has a mismatched record ID.', 422, 'INVALID_RECEIPT')
        with self.transaction() as db:
            self.project(db, owner, pid)
            row = db.execute('SELECT plan,claimed_at FROM connector_commands WHERE project=? AND id=?',
                             (pid, command)).fetchone()
            if not row or row['claimed_at'] is None:
                raise Problem('This connector command has no authorization record.', 404, 'INVALID_RECEIPT')
            detail = canonical_json({'event': 'CONNECTOR_REPORTED', 'command': command, 'state': state})
            previous = db.execute('SELECT 1 FROM events WHERE plan=? AND detail=?', (row['plan'], detail)).fetchone()
            if not previous:
                self.audit_event(db, pid, 'CONNECTOR_REPORTED', row['plan'], command=command, state=state)
        return {'state': state, 'command': command}

    def connector_batch(self, db, bid):
        return db.execute('SELECT * FROM connector_batches WHERE plan=?', (bid,)).fetchone()

    def paired_connector(self, db, pid):
        row = db.execute('SELECT connector_id FROM pairings WHERE project=?', (pid,)).fetchone()
        return row['connector_id'] if row else None

    def start_connector_batch(self, owner, bid, connector_id):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            pid = plan['project']
            if not connector_id or connector_id != self.paired_connector(db, pid):
                raise Problem('Pair the connector with this project first.', 409, 'PAIRING_REQUIRED')
            selected = self.connector_batch(db, bid)
            if selected and selected['connector_id'] == connector_id and plan['state'] == 'RUNNING':
                return self.detail(db, plan)
            state = plan['state']
            if state not in ('APPROVED', 'RUNNING', 'PAUSED') or selected:
                raise Problem('Start a connector batch from an approved plan or an untouched simulator run.',
                              409, 'INVALID_TRANSITION')
            if state != 'APPROVED' and (plan['next_step'] or self.in_flight(db, bid)):
                raise Problem('This simulator run already has an execution history. Finish or stop it first.',
                              409, 'EXECUTION_METHOD_LOCKED')
            revision = plan['revision'] if state == 'APPROVED' else plan['execution_revision']
            self.authorize_execution(db, owner, plan, revision)
            content = self.check_plan(db, plan)
            for proposal in content['proposals']:
                if proposal['executable'] and not RESOURCE_SCHEMAS[proposal['resource']['module']].simulator:
                    raise Problem('This batch has an operation without a local connector adapter.',
                                  422, 'UNSUPPORTED_ADAPTER')
            if state == 'APPROVED':
                self.activate_plan(db, plan)
            elif state == 'PAUSED':
                db.execute("UPDATE plans SET state='RUNNING' WHERE id=?", (bid,))
            db.execute('INSERT INTO connector_batches VALUES(?,?)', (bid, connector_id))
            self.audit_event(db, pid, 'CONNECTOR_BATCH_STARTED', bid, resumed=state != 'APPROVED')
            return self.detail(db, self.plan(db, owner, bid))

    def connector_operation(self, db, bid, step):
        return db.execute('SELECT c.*,d.step,d.receipt FROM connector_batch_operations d '
                          'JOIN connector_commands c ON c.id=d.command WHERE d.plan=? AND d.step=?',
                          (bid, step)).fetchone()

    def connector_dispatch(self, owner, bid, connector_id):
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            batch = self.connector_batch(db, bid)
            if not batch or batch['connector_id'] != connector_id:
                raise Problem('Select the connector already bound to this batch.', 409, 'PAIRING_REQUIRED')
            pid, step = plan['project'], plan['next_step']
            if self.paired_connector(db, pid) != connector_id:
                raise Problem('The batch connector is no longer paired.', 409, 'PAIRING_REQUIRED')
            item = self.current_op(db, plan)
            if item is None or plan['state'] not in RUNNING_STATES:
                return {'status': self.detail(db, plan), 'operation': None}
            existing = self.connector_operation(db, bid, step)
            if existing and existing['claimed_at'] is not None:
                return {'status': self.detail(db, plan),
                        'operation': {'command': existing['id'], 'delivery': 'VERIFY'}}
            if plan['state'] != 'RUNNING':
                return {'status': self.detail(db, plan), 'operation': None}
            try:
                self.authorize_execution(db, owner, plan, plan['execution_revision'])
            except Problem as error:
                if error.code not in {'STALE_APPROVAL', 'DRIFT'}:
                    raise
                db.execute("UPDATE plans SET state='PAUSED' WHERE id=?", (bid,))
                self.audit_event(db, pid, error.code, bid, step=step)
                return {'status': self.detail(db, self.plan(db, owner, bid)), 'operation': None}
            proposal = self.read_proposal(item)
            before, resource = proposal['before'], proposal['resource']
            if (not self.before_matches(self.targets(db, pid, resource), before) or
                    any(len(self.targets(db, pid, dep)) != 1 for dep in proposal['dependencies'])):
                db.execute("UPDATE plans SET state='PAUSED' WHERE id=?", (bid,))
                self.audit_event(db, pid, 'DRIFT_DETECTED', bid, step=step)
                return {'status': self.detail(db, self.plan(db, owner, bid)), 'operation': None}
            command = existing['id'] if existing else secrets.token_hex(16)
            expires, secret = self.now() + CONNECTOR_SECONDS, secrets.token_urlsafe(32)
            packet = {'version': 1, 'command': command, 'project': pid, 'tenant': plan['tenant'],
                      'plan': bid, 'fingerprint': plan['fingerprint'], 'resource': resource,
                      'values': proposal['proposed'], 'expires': expires,
                      'before': {'record_id': before['record_id'], 'values': before['values']} if before else None}
            if existing:
                db.execute('UPDATE connector_commands SET secret_hash=?,expires_at=?,packet=? WHERE id=?',
                           (digest(secret), expires, canonical_json(packet), command))
            else:
                db.execute('INSERT INTO connector_commands VALUES(?,?,?,?,?,?,?,NULL)',
                           (command, pid, bid, connector_id, digest(secret), expires, canonical_json(packet)))
                db.execute('INSERT INTO connector_batch_operations(plan,step,command) VALUES(?,?,?)',
                           (bid, step, command))
                self.audit_event(db, pid, 'CONNECTOR_COMMAND_ISSUED', bid, step=step, command=command)
            expected_id = before['record_id'] if before else 'ext-' + command
            db.execute("UPDATE operations SET state='SAVE_INTENT',expected_id=?,leased_until=? WHERE plan=? AND step=?",
                       (expected_id, expires, bid, step))
            if not existing:
                self.audit_event(db, pid, 'SAVE_INTENT', bid, step=step, expected_id=expected_id, method='connector')
            return {'status': self.detail(db, plan),
                    'operation': {'command': command, 'secret': secret, 'delivery': 'APPLY'}}

    def connector_batch_receipt(self, owner, bid, receipt):
        if not isinstance(receipt, dict) or not isinstance(receipt.get('command'), str):
            raise Problem('Connector returned an invalid result.', 422, 'INVALID_RECEIPT')
        command, state = receipt['command'], receipt.get('state')
        if type(state) is not str or state not in ('VERIFIED', 'DUPLICATE', 'RECONCILE_REQUIRED', 'NO_CHECKPOINT'):
            raise Problem('Connector returned an unsupported result.', 422, 'INVALID_RECEIPT')
        with self.transaction() as db:
            plan = self.plan(db, owner, bid)
            dispatch = db.execute('SELECT c.*,d.step,d.receipt FROM connector_batch_operations d '
                                  'JOIN connector_commands c ON c.id=d.command WHERE d.plan=? AND d.command=?',
                                  (bid, command)).fetchone()
            if dispatch is None:
                raise Problem('This command does not belong to the selected batch.', 404, 'INVALID_RECEIPT')
            if dispatch['receipt'] is not None:
                return self.detail(db, plan)
            item = self.current_op(db, plan)
            if (not item or item['step'] != dispatch['step'] or item['state'] not in
                    ('SAVE_INTENT', 'RECONCILE_REQUIRED') or plan['execution_revision'] != plan['current_revision']):
                raise Problem('The result does not match the current operation.', 409, 'STALE_RECEIPT')
            if state == 'NO_CHECKPOINT' and dispatch['expires_at'] > self.now():
                return {**self.detail(db, plan), 'waiting_for_readback': True}
            if dispatch['claimed_at'] is None:
                raise Problem('This command was never authorized by the paired connector.', 409, 'INVALID_RECEIPT')
            if state in ('RECONCILE_REQUIRED', 'NO_CHECKPOINT'):
                return self.record_connector_uncertainty(db, owner, plan, item, command, state)
            proposal = self.read_proposal(item)
            record, effect = receipt.get('record'), receipt.get('effect')
            values = receipt.get('values')
            try:
                values_match = isinstance(values, dict) and canonical_json(values) == canonical_json(proposal['proposed'])
            except (ValueError, RecursionError):
                values_match = False
            expected_effect = 'updated' if proposal['before'] else 'created'
            if (not isinstance(record, str) or len(record) > 160 or not record or
                    not values_match or
                    (state == 'VERIFIED' and (record != item['expected_id'] or effect != expected_effect)) or
                    (state == 'DUPLICATE' and (effect != 'existing_identical' or
                                             (proposal['before'] and record != item['expected_id'])))):
                raise Problem('Connector readback did not match the approved record, effect, and values.',
                              422, 'INVALID_RECEIPT')
            pid, resource = plan['project'], proposal['resource']
            if not self.before_matches(self.targets(db, pid, resource), proposal['before']):
                return self.record_connector_uncertainty(db, owner, plan, item, command, 'DRIFT')
            other_key = db.execute('SELECT 1 FROM targets WHERE project=? AND module=? AND record_id=? AND key<>?',
                                   (pid, resource['module'], record, resource['key'])).fetchone()
            if other_key:
                return self.record_connector_uncertainty(db, owner, plan, item, command, 'AMBIGUOUS_RECORD_ID')
            version = digest([record, values])
            db.execute('DELETE FROM targets WHERE project=? AND module=? AND key=?',
                       (pid, resource['module'], resource['key']))
            db.execute('INSERT INTO targets VALUES(?,?,?,?,?,?)',
                       (pid, resource['module'], resource['key'], record, version, canonical_json(values)))
            retained = {'command': command, 'state': state, 'record': record, 'effect': effect,
                        'version': version, 'received_at': self.now()}
            db.execute('UPDATE connector_batch_operations SET receipt=?,effect=? WHERE plan=? AND step=?',
                       (canonical_json(retained), effect, bid, item['step']))
            db.execute('UPDATE operations SET expected_id=? WHERE plan=? AND step=?', (record, bid, item['step']))
            self.audit_event(db, pid, 'CONNECTOR_REPORTED', bid, command=command, step=item['step'],
                             state=state, effect=effect, observed_id=record)
            self.finish_step(db, plan, item, 'VERIFIED', version)
            return {**self.detail(db, self.plan(db, owner, bid)),
                    'latest_result': {'source_index': proposal['index'], 'state': 'VERIFIED',
                                      'expected_id': record, 'connector_receipt': retained}}

    def record_connector_uncertainty(self, db, owner, plan, item, command, reason):
        bid = plan['id']
        db.execute("UPDATE operations SET state='RECONCILE_REQUIRED' WHERE plan=? AND step=?", (bid, item['step']))
        db.execute("UPDATE plans SET state='RECONCILE_REQUIRED' WHERE id=?", (bid,))
        if item['state'] != 'RECONCILE_REQUIRED':
            self.audit_event(db, plan['project'], 'READBACK_UNCONFIRMED', bid, step=item['step'],
                             command=command, reason=reason)
        return self.detail(db, self.plan(db, owner, bid))

    def execution_report(self, owner, bid):
        with self.connect() as db:
            db.execute('BEGIN')
            plan = self.plan(db, owner, bid)
            details = self.detail(db, plan)
            rows = db.execute('SELECT o.*,d.command,d.receipt FROM operations o '
                              'LEFT JOIN connector_batch_operations d ON d.plan=o.plan AND d.step=o.step '
                              'WHERE o.plan=? ORDER BY o.step', (bid,))
            operations = []
            for row in rows:
                proposal = self.read_proposal(row)
                operations.append({
                    'step': row['step'], 'source_index': proposal['index'], 'resource': proposal['resource'],
                    'action': proposal['action'], 'state': row['state'], 'expected_id': row['expected_id'],
                    'expected_values': proposal['proposed'], 'before_version': proposal['verification']['before_version'],
                    'verified_at': row['verified_at'], 'observed_version': row['observed_version'],
                    'connector_command': row['command'], 'connector_receipt': json.loads(row['receipt']) if row['receipt'] else None,
                    'lease_expires_at': row['leased_until'] if row['state'] == 'SAVE_INTENT' else None,
                })
            return {**details, 'operations': operations}

    def snapshot_history(self, owner, pid, revision=None):
        with self.connect() as db:
            db.execute('BEGIN')
            project = self.project(db, owner, pid)
            if revision is None:
                rows = db.execute('SELECT revision,fingerprint,captured_at FROM snapshots WHERE project=? '
                                  'ORDER BY revision DESC LIMIT 100', (pid,))
                return {'project': pid, 'tenant': project['tenant'], 'revision': project['revision'],
                        'snapshots': [dict(row) for row in rows]}
            if type(revision) is not int or revision < 0:
                raise Problem('Select a valid snapshot revision.', 422, 'INVALID_SNAPSHOT')
            item = db.execute('SELECT * FROM snapshots WHERE project=? AND revision=?', (pid, revision)).fetchone()
            if item is None:
                raise Problem('That project has no stored snapshot for this revision.', 404, 'SNAPSHOT_NOT_FOUND')
            return {'project': pid, 'tenant': project['tenant'], 'revision': revision,
                    'fingerprint': item['fingerprint'], 'captured_at': item['captured_at'],
                    'records': json.loads(item['records']), 'coverage': self.snapshot_coverage(db, pid, revision)}
