"""Durable workbook review and offline question execution."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import json
import hashlib
import hmac
import re
from pathlib import Path
import secrets
import sqlite3
import time
from uuid import uuid4

from catalog import Problem
from question_creation import contract
from question_import import fingerprint, preview, revise, title_key

SCOPES = ('library', 'job_specific')
APPROVAL = 'RUN QUESTION SIMULATION'
IN_PROGRESS = ('SAVE_INTENT', 'API_REQUESTED', 'VERIFYING')
ELIGIBLE = ('PENDING', 'NEW_QUESTION')
UNFINISHED = (*ELIGIBLE, *IN_PROGRESS, 'SAVE_UNCONFIRMED', 'LOOKUP_UNCONFIRMED')
VERIFIED = ('CREATED_FULLY_VERIFIED', 'EXISTING_FULL_MATCH')
LEASE_SECONDS = 45

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS batches (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, review TEXT NOT NULL, stage TEXT NOT NULL,
    revision INTEGER NOT NULL, plan TEXT, approval TEXT,
    created REAL NOT NULL, started REAL, updated REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS batch_owner ON batches(owner, created);
CREATE TABLE IF NOT EXISTS rows (
    batch TEXT NOT NULL REFERENCES batches(id) ON DELETE CASCADE, idx INTEGER NOT NULL,
    scope TEXT NOT NULL, config TEXT NOT NULL, fingerprint TEXT NOT NULL, status TEXT NOT NULL,
    classification TEXT, attempts INTEGER NOT NULL DEFAULT 0, requests INTEGER NOT NULL DEFAULT 0,
    api_ms REAL NOT NULL DEFAULT 0, api_status INTEGER, record_id TEXT, diagnosis TEXT, evidence TEXT,
    lease TEXT, lease_until REAL, request_key TEXT,
    PRIMARY KEY(batch, idx)
);
CREATE INDEX IF NOT EXISTS active_rows ON rows(batch, status, idx);
CREATE INDEX IF NOT EXISTS leased_rows ON rows(batch, lease_until) WHERE lease IS NOT NULL;
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, batch TEXT NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
    idx INTEGER, at REAL NOT NULL, event TEXT NOT NULL, data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS event_batch ON events(batch, id);
CREATE TABLE IF NOT EXISTS mock_library (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, scope TEXT NOT NULL, title_key TEXT NOT NULL,
    config TEXT NOT NULL, request_key TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS mock_title ON mock_library(owner, scope, title_key);
"""

class AdapterError(Exception):
    def __init__(self, code, message, status=None, *, definite=False, pause=False):
        super().__init__(message)
        self.code, self.status, self.definite, self.pause = code, status, definite, pause

class MockAdapter:
    """Store simulated records apart from execution checkpoints for independent readback."""
    def __init__(self, database):
        self.database = database

    def find(self, owner, scope, title):
        with self.database.connect() as db:
            return [r['id'] for r in db.execute(
                'SELECT id FROM mock_library WHERE owner=? AND scope=? AND title_key=? ORDER BY id',
                (owner, scope, title_key(title)))]

    def page(self, owner, scope, cursor, limit=100):
        with self.database.connect() as db:
            total = db.execute('SELECT count(*) FROM mock_library WHERE owner=? AND scope=?', (owner, scope)).fetchone()[0]
            items = db.execute(
                'SELECT id,title_key FROM mock_library WHERE owner=? AND scope=? AND id>? ORDER BY id LIMIT ?',
                (owner, scope, cursor or '', limit + 1)).fetchall()
            return {'items': [dict(row) for row in items[:limit]],
                    'next': items[limit - 1]['id'] if len(items) > limit else None, 'total': total}

    def create(self, owner, scope, question, *, request_key=None):
        identifier = 'sim-' + uuid4().hex
        with self.database.connect(write=True) as db:
            key = title_key(question['title'])
            if db.execute('SELECT 1 FROM mock_library WHERE owner=? AND scope=? AND title_key=?',
                          (owner, scope, key)).fetchone():
                raise AdapterError('DUPLICATE_RACE', 'A question with this title now exists.', 409, definite=True)
            db.execute('INSERT INTO mock_library(id,owner,scope,title_key,config,request_key) VALUES (?,?,?,?,?,?)',
                       (identifier, owner, scope, key, encode(question), request_key))
        return identifier

    def get(self, owner, scope, identifier):
        with self.database.connect() as db:
            row = db.execute('SELECT * FROM mock_library WHERE owner=? AND scope=? AND id=?',
                             (owner, scope, identifier)).fetchone()
            if row is None:
                raise AdapterError('READBACK_NOT_FOUND', 'The simulated record could not be read in this scope.', 404)
            return {'id': row['id'], 'owner': row['owner'], 'scope': row['scope'], 'config': json.loads(row['config']),
                    'requestKey': row['request_key']}

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)

def issue(code, detail, *, retry='none', status=None):
    advice = {
        'AUTHENTICATION_FAILED': 'Restore the authorized connection before resuming.',
        'AUTHORIZATION_FAILED': 'Check the required permission before resuming.',
        'RATE_LIMITED': 'Wait for the service before resuming the rejected request.',
        'LOOKUP_INCOMPLETE': 'Re-run a complete scoped lookup before resuming.',
        'SAVE_UNCONFIRMED': 'Use Reconcile to look for an exact saved record.',
        'READBACK_MISMATCH': 'Compare the persisted configuration with the reviewed row.',
        'API_REJECTED': 'Review the failed rule and the submitted configuration.',
    }
    return {'code': code, 'detail': detail, 'suggestion': advice.get(code, 'Review this row and its recorded evidence.'),
            'retry': retry, 'apiStatus': status, 'confidence': 'observed', 'source': 'simulation'}

class QuestionBatches:
    def __init__(self, path, adapter_factory=MockAdapter, clock=time.time):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path.touch(mode=0o600, exist_ok=True)
        self.clock = clock
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript(SCHEMA)
        with self.connect(write=True) as db:
            db.execute("INSERT OR IGNORE INTO settings VALUES ('cookie_key',?)", (secrets.token_hex(32),))
            self.cookie_key = bytes.fromhex(db.execute("SELECT value FROM settings WHERE name='cookie_key'").fetchone()[0])
        self.adapter = adapter_factory(self)

    def cookie(self, candidate=None):
        if isinstance(candidate, str) and re.fullmatch(r'[A-Za-z0-9_-]{43}\.[0-9a-f]{64}', candidate):
            identity, signature = candidate.split('.')
            if hmac.compare_digest(signature, hmac.new(self.cookie_key, identity.encode(), hashlib.sha256).hexdigest()):
                return candidate
        identity = secrets.token_urlsafe(32)
        return identity + '.' + hmac.new(self.cookie_key, identity.encode(), hashlib.sha256).hexdigest()

    @contextmanager
    def connect(self, *, write=False):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA foreign_keys=ON')
            if write:
                db.execute('BEGIN IMMEDIATE')
            with db:
                yield db
        finally:
            db.close()

    def event(self, db, batch, event, row=None, **data):
        if row is not None:
            data = {'scope': row['scope'], 'fingerprint': row['fingerprint'], 'attempt': row['attempts'], **data}
        db.execute('INSERT INTO events(batch,idx,at,event,data) VALUES (?,?,?,?,?)',
                   (batch, row['idx'] if row is not None else None, self.clock(), event, encode(data)))

    def get_batch(self, db, owner, batch):
        if not isinstance(batch, str) or len(batch) != 32:
            raise Problem('Choose a question batch.', 404)
        record = db.execute('SELECT * FROM batches WHERE owner=? AND id=?', (owner, batch)).fetchone()
        if record is None:
            raise Problem('Question batch not found in this workspace.', 404)
        return record

    def save_review(self, db, batch, review):
        db.execute('DELETE FROM rows WHERE batch=?', (batch,))
        rows = []
        for row in review['rows']:
            status = {'VALIDATED': 'PENDING', 'NEEDS_REVIEW': 'VALIDATION_FAILED',
                      'SKIPPED_STANDARD': 'STANDARD_NOT_CREATED'}[row['status']]
            if status == 'PENDING':
                contract(row['question'])
            rows.append((batch, row['index'], row['scope'], encode(row['question']), row['fingerprint'], status))
        db.executemany('INSERT INTO rows(batch,idx,scope,config,fingerprint,status) VALUES (?,?,?,?,?,?)', rows)

    def upload(self, owner, payload):
        review = preview(payload)
        batch = uuid4().hex
        now = self.clock()
        with self.connect(write=True) as db:
            db.execute('INSERT INTO batches(id,owner,review,stage,revision,created,updated) VALUES (?,?,?,?,?,?,?)',
                       (batch, owner, encode(review), 'REVIEW', 1, now, now))
            self.save_review(db, batch, review)
            self.event(db, batch, 'INIT', total=review['total'], workbookFingerprint=review['sha256'])
        return self.snapshot(owner, batch, include_review=True)

    def correct(self, owner, batch, edits):
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            if record['stage'] not in ('REVIEW', 'PLANNED', 'APPROVED'):
                raise Problem('Create a new batch to change a workbook after execution has started.', 409)
            review = revise(json.loads(record['review']), edits)
            self.save_review(db, batch, review)
            db.execute("UPDATE batches SET review=?, stage='REVIEW', revision=revision+1, plan=NULL, approval=NULL, updated=? WHERE id=?",
                       (encode(review), self.clock(), batch))
            self.event(db, batch, 'REVALIDATE', edited=len(edits))
        return self.snapshot(owner, batch, include_review=True)

    def enumerate_library(self, owner, scope):
        index = {}
        cursor = None
        count = None
        seen = set()
        while True:
            page = self.adapter.page(owner, scope, cursor)
            items = page.get('items')
            total = page.get('total')
            if not isinstance(items, list) or type(total) is not int or total < 0 or (count is not None and count != total):
                raise AdapterError('LOOKUP_INCOMPLETE', 'Scoped page counts changed or were missing.')
            count = total
            for item in items:
                identifier = item['id']
                if identifier in seen or (cursor and identifier <= cursor):
                    raise AdapterError('LOOKUP_INCOMPLETE', 'Scoped library pagination repeated a record.')
                seen.add(identifier)
                index.setdefault(item['title_key'], []).append(identifier)
            following = page.get('next')
            if following is None:
                if len(seen) != count:
                    raise AdapterError('LOOKUP_INCOMPLETE', 'Scoped library enumeration did not reach the reported count.')
                return index
            if not items or following != items[-1]['id'] or following == cursor or len(seen) >= count:
                raise AdapterError('LOOKUP_INCOMPLETE', 'Scoped library pagination did not advance.')
            cursor = following

    def readback(self, owner, scope, identifier, expected_request=None):
        record = self.adapter.get(owner, scope, identifier)
        if not isinstance(record, dict) or (record.get('owner'), record.get('scope'), record.get('id')) != (owner, scope, identifier):
            raise AdapterError('READBACK_SCOPE_MISMATCH', 'Readback did not match the expected workspace, scope and record ID.')
        if expected_request and record.get('requestKey') != expected_request:
            raise AdapterError('READBACK_REQUEST_MISMATCH', 'Readback matched a different simulated request.')
        try:
            return contract(record.get('config'))
        except Problem as error:
            raise AdapterError('READBACK_SCHEMA_MISMATCH', error.message) from error

    def classify(self, owner, scope, question, matches=None):
        if matches is None:
            matches = self.adapter.find(owner, scope, question['title'])
        if not isinstance(matches, list) or any(not isinstance(x, str) or not x for x in matches):
            raise AdapterError('LOOKUP_INCOMPLETE', 'Exact-title lookup did not return a complete record list.')
        if len(matches) > 1:
            return 'DUPLICATE_CONFLICT', None, None
        if not matches:
            return 'NEW_QUESTION', None, None
        actual = self.readback(owner, scope, matches[0])
        if actual == question:
            return 'EXISTING_FULL_MATCH', matches[0], actual
        if all(actual[key] == question[key] for key in ('title', 'question', 'type')):
            return 'EXISTING_TEXT_MATCH', matches[0], actual
        return 'EXISTING_CONFIGURATION_MISMATCH', matches[0], actual

    def plan(self, owner, batch, mode, scope):
        if mode not in ('AUTO', 'FAST', 'FULL') or scope not in ('both', *SCOPES):
            raise Problem('Choose a lookup mode and question scope.')
        with self.connect() as db:
            record = self.get_batch(db, owner, batch)
            if record['stage'] not in ('REVIEW', 'PLANNED', 'APPROVED'):
                raise Problem('This batch has already started.', 409)
            rows = db.execute("SELECT * FROM rows WHERE batch=? AND status NOT IN ('VALIDATION_FAILED','STANDARD_NOT_CREATED') ORDER BY idx",
                              (batch,)).fetchall()
        selected = [row for row in rows if scope in ('both', row['scope'])]
        lookup = ('FULL' if len(selected) >= 300 else 'FAST') if mode == 'AUTO' else mode
        scopes = {row['scope'] for row in selected}
        classifications = []
        blocker = None
        try:
            indexes = {key: self.enumerate_library(owner, key) for key in scopes} if lookup == 'FULL' else {}
            for row in selected:
                question = contract(json.loads(row['config']))
                key = row['scope']
                matches = indexes[key].get(title_key(question['title']), []) if lookup == 'FULL' else None
                result, identifier, actual = self.classify(owner, key, question, matches)
                classifications.append((row, result, identifier, actual))
        except (AdapterError, TimeoutError, KeyError, TypeError) as error:
            blocker = issue(getattr(error, 'code', 'LOOKUP_INCOMPLETE'), 'Scoped lookup could not establish a complete plan.',
                            retry='lookup', status=getattr(error, 'status', None))
            classifications = [(row, 'LOOKUP_UNCONFIRMED', None, None) for row in selected]
        counts = Counter(item[1] for item in classifications)
        plan = {'batch': batch, 'revision': record['revision'], 'target': 'Local simulation', 'mode': lookup, 'scope': scope,
                'create': counts['NEW_QUESTION'], 'excluded': len(json.loads(record['review'])['rows']) - counts['NEW_QUESTION'],
                'classifications': dict(counts), 'blocker': blocker}
        plan['fingerprint'] = fingerprint([plan, [(r['idx'], r['fingerprint'], status, identifier, actual)
                                                  for r, status, identifier, actual in classifications]])
        with self.connect(write=True) as db:
            fresh = self.get_batch(db, owner, batch)
            if fresh['revision'] != record['revision'] or fresh['stage'] not in ('REVIEW', 'PLANNED', 'APPROVED'):
                raise Problem('The review changed while planning. Prepare a new plan.', 409)
            db.execute("UPDATE rows SET status='PENDING', classification=NULL, record_id=NULL, diagnosis=NULL, evidence=NULL WHERE batch=? AND status NOT IN ('VALIDATION_FAILED','STANDARD_NOT_CREATED')",
                       (batch,))
            for row, classification, identifier, actual in classifications:
                status = self.classified_status(classification)
                self.set_row(db, row, status, classification=classification, record_id=identifier,
                             evidence=encode(actual) if actual is not None else None,
                             diagnosis=encode(blocker or self.conflict(classification)) if status in ('CONFLICT','LOOKUP_UNCONFIRMED','EXISTING_TEXT_MATCH') else None)
            if scope != 'both':
                db.execute("UPDATE rows SET status='EXCLUDED_SCOPE' WHERE batch=? AND scope<>? AND status='PENDING'", (batch, scope))
            db.execute("UPDATE batches SET stage='PLANNED', plan=?, approval=NULL, updated=? WHERE id=?", (encode(plan), self.clock(), batch))
            self.event(db, batch, 'CLASSIFY', counts=dict(counts), lookup=lookup, blocked=bool(blocker))
        return self.snapshot(owner, batch)

    @staticmethod
    def classified_status(classification):
        if classification in ('DUPLICATE_CONFLICT', 'EXISTING_CONFIGURATION_MISMATCH'):
            return 'CONFLICT'
        return classification

    @staticmethod
    def conflict(classification):
        return issue(classification, {
            'DUPLICATE_CONFLICT': 'More than one exact title exists in this scope.',
            'EXISTING_CONFIGURATION_MISMATCH': 'An existing title has a different question text or type.',
            'EXISTING_TEXT_MATCH': 'The title, question text and type match. Other configuration differs.',
        }.get(classification, 'The scoped lookup requires review.'))

    def approve(self, owner, batch, supplied, phrase):
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            plan = json.loads(record['plan'] or 'null')
            if record['stage'] != 'PLANNED' or not plan or plan['blocker'] or not plan['create']:
                raise Problem('Prepare a simulation plan with eligible new questions first.', 409)
            if phrase != APPROVAL or not isinstance(supplied, str) or not secrets.compare_digest(supplied, plan['fingerprint']):
                raise Problem('Approval must match the current plan fingerprint.', 403, 'PLAN_APPROVAL_REQUIRED')
            db.execute("UPDATE batches SET stage='APPROVED', approval=?, updated=? WHERE id=?", (supplied, self.clock(), batch))
            self.event(db, batch, 'APPROVED', fingerprint=supplied)
        return self.snapshot(owner, batch)

    def control(self, owner, batch, action):
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            allowed = {'start': ('APPROVED',), 'pause': ('RUNNING',), 'resume': ('PAUSED',),
                       'cancel': ('REVIEW','PLANNED','APPROVED','RUNNING','PAUSED')}[action]
            if record['stage'] not in allowed:
                raise Problem('This action is unavailable for the current batch stage.', 409)
            if action in ('start', 'resume'):
                if not record['approval'] or record['approval'] != json.loads(record['plan'])['fingerprint']:
                    raise Problem('The current plan requires approval.', 403)
                if db.execute("SELECT 1 FROM rows WHERE batch=? AND status IN ('SAVE_UNCONFIRMED','SAVE_INTENT','API_REQUESTED','VERIFYING')", (batch,)).fetchone():
                    raise Problem('Reconcile the in-flight or unconfirmed save before resuming.', 409)
                stage = 'RUNNING'
            else:
                stage = 'PAUSED' if action == 'pause' else 'CANCELLED'
            if action == 'cancel':
                db.execute("UPDATE rows SET status='CANCELLED' WHERE batch=? AND status IN ('PENDING','NEW_QUESTION','LOOKUP_UNCONFIRMED')",
                           (batch,))
            now = self.clock()
            db.execute('UPDATE batches SET stage=?, started=CASE WHEN ? THEN COALESCE(started,?) ELSE started END, updated=? WHERE id=?',
                       (stage, stage == 'RUNNING', now, now, batch))
            self.event(db, batch, stage)
        return self.snapshot(owner, batch)

    def set_row(self, db, row, status, **fields):
        assignments = ', '.join(f'{name}=?' for name in fields)
        db.execute('UPDATE rows SET status=?'+ (', '+assignments if assignments else '') + ' WHERE batch=? AND idx=?',
                   (status, *fields.values(), row['batch'], row['idx']))

    def recover(self, db, record):
        batch = record['id']
        expired = db.execute("SELECT * FROM rows WHERE batch=? AND lease IS NOT NULL AND lease_until <= ? AND status IN ('SAVE_INTENT','API_REQUESTED','VERIFYING')",
                             (batch, self.clock())).fetchall()
        for row in expired:
            detail = issue('SAVE_UNCONFIRMED', 'Execution stopped after recording save intent. The request outcome requires reconciliation.', retry='reconcile')
            self.set_row(db, row, 'SAVE_UNCONFIRMED', lease=None, lease_until=None, diagnosis=encode(detail))
            self.event(db, batch, 'OUTCOME', row, status='SAVE_UNCONFIRMED', code=detail['code'])
        if expired and record['stage'] != 'CANCELLED':
            db.execute("UPDATE batches SET stage='PAUSED', updated=? WHERE id=?", (self.clock(), batch))
        return bool(expired)

    def claim(self, owner, batch):
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            if self.recover(db, record) or record['stage'] != 'RUNNING':
                return
            if db.execute('SELECT 1 FROM rows WHERE batch=? AND lease IS NOT NULL', (batch,)).fetchone():
                return
            row = db.execute("SELECT * FROM rows WHERE batch=? AND status='NEW_QUESTION' ORDER BY idx LIMIT 1", (batch,)).fetchone()
            if row is None:
                db.execute("UPDATE batches SET stage='COMPLETE', updated=? WHERE id=?", (self.clock(), batch))
                self.event(db, batch, 'COMPLETE')
                return
            # Lookup is read-only and leaves no write intent. It may be safely repeated after a restart.
            return row

    def start_intent(self, owner, row, lease):
        batch = row['batch']
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            current = db.execute('SELECT * FROM rows WHERE batch=? AND idx=?', (batch, row['idx'])).fetchone()
            if record['stage'] != 'RUNNING' or current['status'] != 'NEW_QUESTION' or db.execute(
                    'SELECT 1 FROM rows WHERE batch=? AND lease IS NOT NULL', (batch,)).fetchone():
                return False
            self.event(db, batch, 'BEGIN', current)
            self.set_row(db, current, 'SAVE_INTENT', lease=lease, lease_until=self.clock()+LEASE_SECONDS,
                         request_key=lease, diagnosis=None)
            self.event(db, batch, 'SAVE_INTENT', current, intendedAttempt=current['attempts']+1)
            return True

    def transition(self, owner, row, lease, status, identifier=None, api_ms=0):
        with self.connect(write=True) as db:
            self.get_batch(db, owner, row['batch'])
            current = db.execute('SELECT * FROM rows WHERE batch=? AND idx=? AND lease=?',
                                 (row['batch'], row['idx'], lease)).fetchone()
            if current is None or current['lease_until'] <= self.clock():
                raise AdapterError('SAVE_UNCONFIRMED', 'The save checkpoint expired.')
            fields = {'lease_until': self.clock()+LEASE_SECONDS}
            if status == 'API_REQUESTED':
                fields.update(attempts=current['attempts']+1, requests=current['requests']+1)
            if identifier:
                fields.update(record_id=identifier, api_status=201, api_ms=current['api_ms']+api_ms)
            self.set_row(db, current, status, **fields)
            self.event(db, row['batch'], status, {**dict(current), **fields}, recordId=identifier)

    def finish(self, owner, row, lease, status, *, identifier=None, diagnosis=None, actual=None, pause=False, classification=None, api_ms=0):
        batch = row['batch']
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            current = db.execute('SELECT * FROM rows WHERE batch=? AND idx=?', (batch, row['idx'])).fetchone()
            if lease and current['lease'] != lease:
                return False
            if not lease and current['status'] not in ('NEW_QUESTION', 'SAVE_UNCONFIRMED'):
                return False
            if not lease and current['lease'] is not None:
                return False
            fields = {'record_id': identifier or current['record_id'], 'lease': None, 'lease_until': None,
                      'diagnosis': encode(diagnosis) if diagnosis else None, 'evidence': encode(actual) if actual else None,
                      'classification': classification or current['classification'], 'api_ms': current['api_ms']+api_ms,
                      'api_status': diagnosis.get('apiStatus') if diagnosis and diagnosis.get('apiStatus') else current['api_status']}
            if status == 'NEW_QUESTION' and record['stage'] == 'CANCELLED':
                status = 'CANCELLED'
            self.set_row(db, current, status, **fields)
            if pause and record['stage'] == 'RUNNING':
                db.execute("UPDATE batches SET stage='PAUSED' WHERE id=?", (batch,))
            db.execute('UPDATE batches SET updated=? WHERE id=?', (self.clock(), batch))
            self.event(db, batch, 'OUTCOME', current, status=status, recordId=fields['record_id'],
                       code=diagnosis.get('code') if diagnosis else None, actual=actual)
            return True

    def run_row(self, owner, row):
        question = contract(json.loads(row['config']))
        scope = row['scope']
        try:
            classification, identifier, actual = self.classify(owner, scope, question)
        except (AdapterError, TimeoutError) as error:
            code = getattr(error, 'code', 'LOOKUP_INCOMPLETE')
            self.finish(owner, row, None, 'NEW_QUESTION', pause=True,
                        diagnosis=issue(code, str(error) or 'Scoped lookup timed out.', retry='resume',
                                        status=getattr(error, 'status', None)))
            return
        if classification != 'NEW_QUESTION':
            status = self.classified_status(classification)
            self.finish(owner, row, None, status, identifier=identifier, actual=actual,
                        diagnosis=None if status == 'EXISTING_FULL_MATCH' else self.conflict(classification),
                        classification=classification)
            return
        lease = uuid4().hex
        if not self.start_intent(owner, row, lease):
            return
        identifier = None
        started = None
        latency_recorded = False
        try:
            self.transition(owner, row, lease, 'API_REQUESTED')
            started = time.perf_counter()
            identifier = self.adapter.create(owner, scope, question, request_key=lease)
            latency = (time.perf_counter()-started)*1000
            if not isinstance(identifier, str) or not identifier:
                raise AdapterError('SAVE_UNCONFIRMED', 'The create response did not include a record ID.')
            self.transition(owner, row, lease, 'VERIFYING', identifier, latency)
            latency_recorded = True
            actual = self.readback(owner, scope, identifier, expected_request=lease)
            if actual != question:
                self.finish(owner, row, lease, 'SAVE_UNCONFIRMED', identifier=identifier, actual=actual, pause=True,
                            diagnosis=issue('READBACK_MISMATCH', 'The saved question differs from the approved configuration.', retry='reconcile'))
                return
            self.finish(owner, row, lease, 'CREATED_FULLY_VERIFIED', identifier=identifier, actual=actual)
        except (AdapterError, TimeoutError) as error:
            definite = isinstance(error, AdapterError) and error.definite
            retry = definite and error.pause
            status = 'NEW_QUESTION' if retry else 'API_REJECTED' if definite else 'SAVE_UNCONFIRMED'
            latency = (time.perf_counter()-started)*1000 if started is not None and not latency_recorded else 0
            self.finish(owner, row, lease, status, identifier=identifier, pause=retry or not definite, api_ms=latency,
                        diagnosis=issue(getattr(error, 'code', 'SAVE_UNCONFIRMED'), str(error) or 'The save response timed out.',
                                        retry='resume' if retry else 'none' if definite else 'reconcile',
                                        status=getattr(error, 'status', None)))

    def step(self, owner, batch, limit=20):
        for _ in range(limit):
            row = self.claim(owner, batch)
            if row is None:
                break
            self.run_row(owner, row)
        return self.snapshot(owner, batch)

    def reconcile(self, owner, batch, index):
        if type(index) is not int:
            raise Problem('Choose an unconfirmed row.')
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            self.recover(db, record)
            row = db.execute("SELECT * FROM rows WHERE batch=? AND idx=? AND status='SAVE_UNCONFIRMED'",
                             (batch, index)).fetchone()
            if row is None:
                raise Problem('This row has no unconfirmed save to reconcile.', 409)
        question = contract(json.loads(row['config']))
        try:
            status, identifier, actual = self.classify(owner, row['scope'], question)
            if status == 'EXISTING_FULL_MATCH' and (not row['record_id'] or row['record_id'] == identifier):
                actual = self.readback(owner, row['scope'], identifier, expected_request=row['request_key'])
                self.finish(owner, row, None, 'CREATED_FULLY_VERIFIED', identifier=identifier, actual=actual)
            else:
                self.finish(owner, row, None, 'SAVE_UNCONFIRMED', diagnosis=issue(
                    'SAVE_UNCONFIRMED', 'Read-only reconciliation found no unique exact saved record.', retry='reconcile'))
        except (AdapterError, TimeoutError) as error:
            self.finish(owner, row, None, 'SAVE_UNCONFIRMED', diagnosis=issue(
                'SAVE_UNCONFIRMED', str(error) or 'Reconciliation could not complete.', retry='reconcile'))
        return self.snapshot(owner, batch)

    def skip_unconfirmed(self, owner, batch, index):
        if type(index) is not int:
            raise Problem('Choose an unconfirmed row.')
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            row = db.execute("SELECT * FROM rows WHERE batch=? AND idx=? AND status='SAVE_UNCONFIRMED'",
                             (batch, index)).fetchone()
            if record['stage'] != 'PAUSED' or row is None:
                raise Problem('Only a paused batch can skip an unconfirmed row.', 409)
            detail = issue('SAVE_UNCONFIRMED', 'Skipped without retry. Whether the prior attempt created this question remains unresolved.',
                           retry='none')
            self.set_row(db, row, 'SKIPPED_UNCONFIRMED', diagnosis=encode(detail))
            db.execute('UPDATE batches SET updated=? WHERE id=?', (self.clock(), batch))
            self.event(db, batch, 'OUTCOME', row, status='SKIPPED_UNCONFIRMED', code=detail['code'])
        return self.snapshot(owner, batch)

    def history(self, owner):
        with self.connect() as db:
            results = db.execute("SELECT id,json_extract(review, '$.filename') AS filename,stage,created,updated FROM batches WHERE owner=? ORDER BY created DESC",
                                 (owner,)).fetchall()
        return {'batches': [{'id': r['id'], 'filename': r['filename'], 'stage': r['stage'],
                             'created': r['created'], 'updated': r['updated']} for r in results]}

    def ledger(self, owner, batch):
        with self.connect() as db:
            self.get_batch(db, owner, batch)
            events = db.execute('SELECT idx,at,event,data FROM events WHERE batch=? ORDER BY id', (batch,)).fetchall()
        return {'environment': 'SIMULATION', 'batch': batch, 'events': [
            {'index': event['idx'], 'timestamp': event['at'], 'stage': event['event'], 'evidence': json.loads(event['data'])}
            for event in events]}

    def snapshot(self, owner, batch, *, include_review=False, include_rows=False):
        with self.connect(write=True) as db:
            record = self.get_batch(db, owner, batch)
            if self.recover(db, record):
                record = self.get_batch(db, owner, batch)
            rows = db.execute('SELECT * FROM rows WHERE batch=? ORDER BY idx', (batch,)).fetchall()
            events = db.execute('SELECT * FROM events WHERE batch=? ORDER BY id DESC LIMIT 25', (batch,)).fetchall()
        counts = Counter(row['status'] for row in rows)
        current = next((row for row in rows if row['lease']), None) or next(
            (row for row in rows if row['status'] in (*ELIGIBLE, 'SAVE_UNCONFIRMED') and row['diagnosis']), None)
        if current is None and record['stage']=='RUNNING':
            current = next((row for row in rows if row['status']=='NEW_QUESTION'), None)
        remaining = sum(counts[key] for key in UNFINISHED)
        completed = len(rows)-remaining
        elapsed = max(0, record['updated']-record['started']) if record['started'] else 0
        attempts = sum(row['attempts'] for row in rows)
        requests = sum(row['requests'] for row in rows)
        processed = sum(row['attempts'] > 0 and row['status'] not in UNFINISHED for row in rows)
        rate = processed/elapsed if elapsed else 0
        review = json.loads(record['review']) if include_review or current is not None else None
        source = next((row for row in review['rows'] if row['index'] == current['idx']), None) if current is not None else None
        return {'id': batch, 'environment': 'SIMULATION', 'stage': record['stage'], 'created': record['created'],
                'plan': json.loads(record['plan'] or 'null'), 'counts': dict(counts), 'remaining': remaining,
                'total': len(rows), 'completed': completed, 'elapsed': elapsed, 'attempts': attempts, 'requests': requests,
                'ratePerSecond': rate, 'estimatedRemainingSeconds': remaining/rate if rate else None,
                'averageCreateLatencyMs': sum(row['api_ms'] for row in rows)/requests if requests else None,
                'current': {**self.public_row(current), 'sheet': source['sheet'], 'row': source['row']} if source else None,
                'events': [{'event': e['event'], 'at': e['at'], 'index': e['idx'], 'evidence': json.loads(e['data'])} for e in events],
                **({'review': review} if include_review else {}),
                **({'results': [self.public_row(row) for row in rows]} if include_rows else {})}

    @staticmethod
    def public_row(row):
        return {'index': row['idx'], 'scope': row['scope'], 'question': json.loads(row['config']),
                'fingerprint': row['fingerprint'], 'status': row['status'], 'classification': row['classification'],
                'attempts': row['attempts'], 'requests': row['requests'], 'apiStatus': row['api_status'],
                'recordId': row['record_id'], 'diagnosis': json.loads(row['diagnosis'] or 'null'),
                'evidence': json.loads(row['evidence'] or 'null'), 'target': 'simulation'}
