const { evaluateExpression } = require('C:/Users/vishu/AppData/Roaming/npm/node_modules/n8n/node_modules/n8n-workflow/dist/cjs/expression-evaluator-proxy');

// Simulate n8n's getParameterValue for jsonBody
function simulateNodeExecution(expr) {
  const data = {
    $json: {
      patient_id: "PID123",
      patient_name: "",
      report_id: "RID456",
      page_images: { "1": "base64data" },
      sections: [{ id: 1 }]
    }
  };

  // If starts with '=', n8n strips the first '='
  let exprToEval = expr;
  if (expr.startsWith('=')) {
    exprToEval = expr.slice(1);
  }

  const jsonBodyParameter = evaluateExpression(exprToEval, data);
  console.log('Tested Expr:', expr);
  console.log('Evaluated to (typeof ' + typeof jsonBodyParameter + '):', jsonBodyParameter);

  // Now execute HttpRequestV3 logic:
  let requestBody;
  try {
    if (typeof jsonBodyParameter !== 'object' && jsonBodyParameter !== null) {
      requestBody = JSON.parse(jsonBodyParameter);
    } else {
      requestBody = jsonBodyParameter;
    }
    console.log('RESULT: SUCCESS! requestBody is object with keys:', Object.keys(requestBody));
  } catch (e) {
    console.log('RESULT: FAILED! Error:', `The value in the "JSON Body" field is not valid JSON (${e.message})`);
  }
  console.log('========================================================');
}

simulateNodeExecution("={{ JSON.stringify({\n  patient_id: $json.patient_id,\n  patient_name: $json.patient_name || '',\n  report_id: $json.report_id,\n  page_images: $json.page_images,\n  sections: $json.sections\n}) }}");
simulateNodeExecution("=={{ JSON.stringify({\n  patient_id: $json.patient_id\n}) }}");
simulateNodeExecution("={{ $json }}");
simulateNodeExecution("{{ $json }}");
