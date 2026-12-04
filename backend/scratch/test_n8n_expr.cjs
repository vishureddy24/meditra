const { isExpression, Workflow } = require('C:/Users/vishu/AppData/Roaming/npm/node_modules/n8n/node_modules/n8n-workflow');

console.log('isExpression("=={{ 1 }}"):', isExpression('=={{ 1 }}'));
console.log('isExpression("={{ 1 }}"):', isExpression('={{ 1 }}'));
console.log('isExpression("{{ 1 }}"):', isExpression('{{ 1 }}'));

// Create a minimal workflow to evaluate expressions
const workflow = new Workflow({
  nodes: [
    {
      id: '1',
      name: 'Test',
      type: 'n8n-nodes-base.code',
      typeVersion: 1,
      position: [0, 0],
      parameters: {}
    }
  ],
  connections: {},
  active: false,
  nodeTypes: { getByNameAndVersion: () => ({}) }
});

const itemData = {
  json: {
    patient_id: "PID123",
    patient_name: "John Doe",
    report_id: "RID456",
    page_images: { "1": "base64img" },
    sections: [{ id: 1 }]
  }
};

const testExprs = [
  "=={{ JSON.stringify({ patient_id: $json.patient_id }) }}",
  "={{ JSON.stringify({ patient_id: $json.patient_id }) }}",
  "={{ $json }}",
  "{{ $json }}"
];

for (const expr of testExprs) {
  try {
    const res = workflow.expression.getParameterValue(expr, { runIndex: 0, itemIndex: 0 }, 0, 0, 'Test', [itemData]);
    console.log('\n--- Testing:', expr.slice(0, 30), '---');
    console.log('Result type:', typeof res);
    console.log('Result:', typeof res === 'object' ? JSON.stringify(res) : res);
    if (typeof res === 'string') {
      try {
        JSON.parse(res);
        console.log('JSON.parse: SUCCESS');
      } catch (err) {
        console.log('JSON.parse: FAILED ->', err.message);
      }
    }
  } catch (e) {
    console.log('\n--- Error evaluating:', expr.slice(0, 30), '---');
    console.log(e.message);
  }
}
