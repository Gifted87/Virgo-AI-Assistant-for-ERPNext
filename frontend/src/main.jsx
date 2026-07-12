import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'

window.initAIAssistant = (container) => {
  const root = ReactDOM.createRoot(container);
  root.render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
};

const devRoot = document.getElementById('root');
if (devRoot) {
  window.initAIAssistant(devRoot);
}
