const { evaluateExpression } = require('C:/Users/vishu/AppData/Roaming/npm/node_modules/n8n/node_modules/n8n-workflow/dist/cjs/expression-evaluator-proxy');

const data = {
  $json: {
    type: "Diagnosis",
    page: 1,
    bbox: [10, 20, 30, 40],
    reading_order: 1,
    image_base64: "abc"
  }
};

const res = evaluateExpression('{{ ({ patient_id: "PID", report_id: "RID", section: $json }) }}', data);
console.log('Result type:', typeof res);
console.log('Result:', res);
