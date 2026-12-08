const common = new Set(["radio", "select", "info", "checkbox", "currency", "text"]);
const fields = new Set(["question", "type", "inputSize", "selectionType", "answers", "diversity",
  "currency", "required", "category", "questionSet"]);

function validateQuestion(key, values) {
  if (typeof key !== "string" || !key || key.length > 160 || key.includes(":") ||
      !values || typeof values !== "object" || Array.isArray(values) ||
      Object.keys(values).some(field => !fields.has(field)) ||
      typeof values.question !== "string" || !values.question || [...values.question].length > 2000 ||
      !common.has(values.type)) throw new Error("Unsupported question instruction.");
  for (const [name, value] of Object.entries(values)) {
    if (name === "answers") {
      if (!Array.isArray(value) || value.length > 200 ||
          value.some(item => typeof item !== "string" || !item.trim() || [...item].length > 400)) {
        throw new Error("Invalid question options.");
      }
    } else if (name === "required" || name === "diversity") {
      if (typeof value !== "boolean") throw new Error("Invalid question flag.");
    } else if (typeof value !== "string" || [...value].length > 2000) {
      throw new Error("Invalid question text field.");
    }
  }
  if (values.type === "select" && (!["single", "multiple"].includes(values.selectionType) ||
      (values.answers?.length ?? 0) < 2)) throw new Error("Selection questions require options.");
  if (values.type === "text" && !["small", "large"].includes(values.inputSize)) {
    throw new Error("Free text questions require an input size.");
  }
  if (values.type === "currency" && !/^[A-Z]{3}$/.test(values.currency || "")) {
    throw new Error("Currency questions require a currency code.");
  }
}

function localResource(scope, fields, required) {
  return Object.freeze({
    scope, live: false, observedTypes: [],
    validate(key, values) {
      if (typeof key !== "string" || !key || key.length > 160 || key.includes(":") ||
          !values || typeof values !== "object" || Array.isArray(values) ||
          required.some(name => typeof values[name] !== "string" || !values[name].trim()) ||
          Object.entries(values).some(([name, value]) => !Object.hasOwn(fields, name) ||
            typeof value !== fields[name] || (typeof value === "string" && [...value].length > 2000))) {
        throw new Error("Unsupported synthetic configuration payload.");
      }
    },
  });
}

export const adapters = Object.freeze({
  screening_question: Object.freeze({
    scope: "library", validate: validateQuestion, live: false,
    observedTypes: ["radio", "single selection", "multiple selection", "info", "checkbox", "currency"],
  }),
  job_specific_question: Object.freeze({
    scope: "job_specific", validate: validateQuestion, live: false,
    observedTypes: ["radio", "single selection", "info", "checkbox", "currency"],
  }),
  job_field: localResource("job_fields", {label: "string", category: "string", visible: "boolean"}, ["label", "category"]),
  org_field: localResource("organization_fields", {label: "string", visible: "boolean"}, ["label"]),
  field_option: localResource("field_options", {label: "string"}, ["label"]),
  department: localResource("departments", {name: "string"}, ["name"]),
  location: localResource("locations", {name: "string", city: "string", country: "string"}, ["name", "city", "country"]),
});
