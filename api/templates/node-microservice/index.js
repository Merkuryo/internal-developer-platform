// {{service_name}} — Node.js microservice scaffolded by the IDP
// Team: {{team}}

const express = require('express');
const app = express();
const PORT = process.env.PORT || {{port}};

app.use(express.json());

app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: '{{service_name}}' });
});

app.get('/', (req, res) => {
  res.json({ message: 'Hello from {{service_name}}' });
});

app.listen(PORT, () => {
  console.log(`{{service_name}} listening on port ${PORT}`);
});

module.exports = app;
