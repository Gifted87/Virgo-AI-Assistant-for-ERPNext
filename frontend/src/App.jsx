import React, { useState, useEffect, useRef } from 'react';
import { 
  Brain, 
  Database, 
  Code, 
  Terminal, 
  ChevronDown, 
  ChevronUp, 
  Send, 
  Key, 
  Eye, 
  EyeOff, 
  Sparkles,
  ShieldAlert,
  CheckCircle2,
  XCircle,
  HelpCircle,
  Info
} from 'lucide-react';
import { Marked } from 'marked';

// Initialize marked
const marked = new Marked();
marked.setOptions({
  breaks: true,
  gfm: true
});

const BACKEND_URL = 'http://localhost:8050';

const getSqlFromArgs = (argumentsStr) => {
  try {
    const parsed = typeof argumentsStr === 'string' ? JSON.parse(argumentsStr) : argumentsStr;
    return parsed?.sql_query || argumentsStr;
  } catch (e) {
    return argumentsStr;
  }
};

const getPythonFromArgs = (argumentsStr) => {
  try {
    const parsed = typeof argumentsStr === 'string' ? JSON.parse(argumentsStr) : argumentsStr;
    return parsed?.code || argumentsStr;
  } catch (e) {
    return argumentsStr;
  }
};

// Collapsible Working Steps Console
function WorkingsConsole({ 
  reasoning, 
  toolCalls, 
  permissionRequest, 
  isLive, 
  onApprove, 
  onReject 
}) {
  const [isOpen, setIsOpen] = useState(isLive);
  
  useEffect(() => {
    if (isLive) {
      setIsOpen(true);
    }
  }, [isLive]);

  const hasWorkings = reasoning || (toolCalls && toolCalls.length > 0) || permissionRequest;
  if (!hasWorkings) return null;

  let statusText = "Completed";
  let statusClass = "completed";
  if (isLive) {
    statusText = "Analyzing & Executing...";
    statusClass = "working";
  } else if (permissionRequest && permissionRequest.status === 'pending') {
    statusText = "Action Approval Required";
    statusClass = "awaiting";
  } else if (permissionRequest && permissionRequest.status === 'rejected') {
    statusText = "Action Cancelled";
    statusClass = "cancelled";
  }

  return (
    <div className={`workings-console ${isOpen ? 'expanded' : 'collapsed'}`}>
      <div className="workings-console-header" onClick={() => setIsOpen(!isOpen)}>
        <div className="header-left">
          <Terminal size={14} className={`console-icon ${isLive ? 'animate-pulse' : ''}`} />
          <span className="console-title">Execution Pipeline</span>
          <span className={`status-badge ${statusClass}`}>{statusText}</span>
        </div>
        <div className="header-right">
          {isOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
        </div>
      </div>
      
      {isOpen && (
        <div className="workings-console-body">
          {/* Reasoning / Thought Block */}
          {reasoning && (
            <div className="console-step thought-step">
              <div className="step-label">
                <Brain size={13} className="text-purple-400" />
                <span>Thinking Process</span>
              </div>
              <div className="step-content thought-content-text">
                {reasoning}
              </div>
            </div>
          )}
          
          {/* Tool Calls */}
          {toolCalls && toolCalls.length > 0 && (
            <div className="console-steps-container">
              {toolCalls.map((tc, idx) => {
                const isSql = tc.name === 'run_sql_query';
                return (
                  <div key={tc.id || idx} className={`console-step tool-step ${isSql ? 'sql' : 'python'}`}>
                    <div className="step-label">
                      {isSql ? <Database size={13} /> : <Code size={13} />}
                      <span>Tool Call: {tc.name}</span>
                    </div>
                    <div className="step-content">
                      <pre className="code-display">
                        <code>
                          {isSql ? getSqlFromArgs(tc.arguments) : getPythonFromArgs(tc.arguments)}
                        </code>
                      </pre>
                      
                      {tc.observation && (
                        <div className="step-observation">
                          <div className="observation-header">
                            <Terminal size={11} />
                            <span>Observation Result</span>
                          </div>
                          <pre className="observation-display">
                            <code>{tc.observation}</code>
                          </pre>
                        </div>
                      )}
                      
                      {tc.plot_url && (
                        <div className="plot-display">
                          <img 
                            src={typeof frappe !== 'undefined' ? tc.plot_url : `${BACKEND_URL}${tc.plot_url}`} 
                            alt="Generated Chart" 
                          />
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Permission Request Dialog */}
          {permissionRequest && (
            <div className={`permission-card status-${permissionRequest.status}`}>
              <div className="permission-header">
                <ShieldAlert size={16} className="warning-shield" />
                <span className="permission-title">Action Authorization Required</span>
              </div>
              <div className="permission-body">
                <p className="permission-desc">
                  Virgo is requesting permission to execute the following modifying database or server operation:
                </p>
                <pre className="permission-code-box">
                  <code>
                    {permissionRequest.name === 'run_sql_query' 
                      ? getSqlFromArgs(permissionRequest.arguments)
                      : getPythonFromArgs(permissionRequest.arguments)
                    }
                  </code>
                </pre>
                
                {permissionRequest.status === 'pending' ? (
                  <div className="permission-actions">
                    <button onClick={onApprove} className="btn-action btn-approve">
                      <CheckCircle2 size={14} style={{ marginRight: '6px' }} />
                      Approve & Run
                    </button>
                    <button onClick={onReject} className="btn-action btn-reject">
                      <XCircle size={14} style={{ marginRight: '6px' }} />
                      Reject Action
                    </button>
                  </div>
                ) : (
                  <div className="permission-resolved-status">
                    {permissionRequest.status === 'approved' ? (
                      <span className="text-success-status">✔ Permission Granted & Executed</span>
                    ) : (
                      <span className="text-danger-status">✖ Permission Denied by User</span>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [prompt, setPrompt] = useState('');
  const [apiKey, setApiKey] = useState(() => localStorage.getItem('virgo_api_key') || '');
  const [showApiKey, setShowApiKey] = useState(false);
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');
  
  const messagesEndRef = useRef(null);

  // Auto-scroll to bottom when messages update
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, statusMessage]);

  // Persist API key
  const handleApiKeyChange = (e) => {
    const val = e.target.value;
    setApiKey(val);
    localStorage.setItem('virgo_api_key', val);
  };

  const handleSuggestionClick = (query) => {
    setPrompt(query);
  };

  const updateMessageAt = (index, updatedMsg) => {
    setMessages(prev => {
      const clone = [...prev];
      clone[index] = { ...updatedMsg };
      return clone;
    });
  };

  const handleSubmit = async (e) => {
    if (e) e.preventDefault();
    if (!prompt.trim() || isLoading) return;
    
    const userMessage = {
      role: 'user',
      content: prompt
    };

    setMessages(prev => [...prev, userMessage]);
    setPrompt('');
    setIsLoading(true);
    setStatusMessage('Virgo is thinking...');

    let currentAssistantMessage = {
      role: 'assistant',
      content: '',
      reasoning_content: '',
      tool_calls: [],
      permission_request: null
    };

    setMessages(prev => [...prev, currentAssistantMessage]);
    const assistantIndex = messages.length + 1; // Current message index in list

    // Build standard history payload
    const historyPayload = buildHistoryPayload(messages);

    try {
      const isFrappe = typeof frappe !== 'undefined';
      const fetchUrl = isFrappe 
        ? '/api/method/ai_assistant.ai_assistant.page.virgo.virgo.run_ai_chat'
        : `${BACKEND_URL}/api/chat`;

      const headers = {
        'Content-Type': 'application/json'
      };
      if (isFrappe) {
        headers['X-Frappe-CSRF-Token'] = frappe.csrf_token;
      }

      const response = await fetch(fetchUrl, {
        method: 'POST',
        headers: headers,
        body: JSON.stringify({
          prompt: userMessage.content,
          history: historyPayload,
          api_key: apiKey
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error ${response.status}`);
      }

      await parseStream(response, assistantIndex, currentAssistantMessage);

    } catch (error) {
      console.error('Fetch error:', error);
      setStatusMessage('');
      currentAssistantMessage.content = `**System Error:** Failed to communicate with backend. Details: ${error.message}`;
      updateMessageAt(assistantIndex, currentAssistantMessage);
      setIsLoading(false);
    }
  };

  // Helper to construct OpenAI compatible history payload
  const buildHistoryPayload = (msgList) => {
    const payload = [];
    for (const m of msgList) {
      if (m.role === 'user') {
        payload.push({ role: 'user', content: m.content });
      } else if (m.role === 'assistant') {
        const assistantMsg = {
          role: 'assistant',
          content: m.content || null,
          reasoning_content: m.reasoning_content || undefined
        };
        if (m.tool_calls && m.tool_calls.length > 0) {
          assistantMsg.tool_calls = m.tool_calls.map(tc => ({
            id: tc.id,
            type: 'function',
            function: { name: tc.name, arguments: tc.arguments }
          }));
        }
        payload.push(assistantMsg);

        if (m.tool_calls && m.tool_calls.length > 0) {
          for (const tc of m.tool_calls) {
            payload.push({
              role: 'tool',
              tool_call_id: tc.id,
              name: tc.name,
              content: tc.observation || ''
            });
          }
        }
      }
    }
    return payload;
  };

  // Stream parser logic
  const parseStream = async (response, msgIndex, targetMsg) => {
    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let currentAssistantMessage = { ...targetMsg };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n\n');
      buffer = lines.pop();

      for (const line of lines) {
        if (!line.trim() || !line.startsWith('data:')) continue;
        
        const eventJson = line.substring(5).trim();
        try {
          const event = JSON.parse(eventJson);
          
          if (event.type === 'thought_delta') {
            setStatusMessage('Reasoning...');
            currentAssistantMessage.reasoning_content += event.content;
            updateMessageAt(msgIndex, currentAssistantMessage);
          } 
          else if (event.type === 'content_delta') {
            setStatusMessage('Generating answer...');
            currentAssistantMessage.content = (currentAssistantMessage.content || '') + event.content;
            updateMessageAt(msgIndex, currentAssistantMessage);
          } 
          else if (event.type === 'tool_call') {
            setStatusMessage(`Executing operation: ${event.name}...`);
            if (!currentAssistantMessage.tool_calls.find(t => t.id === event.id)) {
              currentAssistantMessage.tool_calls.push({
                id: event.id,
                name: event.name,
                arguments: event.arguments,
                observation: '',
                plot_url: null
              });
              updateMessageAt(msgIndex, currentAssistantMessage);
            }
          } 
          else if (event.type === 'observation') {
            setStatusMessage(`Received response from tool...`);
            const tc = currentAssistantMessage.tool_calls.find(t => t.id === event.id);
            if (tc) {
              tc.observation = event.content;
              tc.plot_url = event.plot_url;
              updateMessageAt(msgIndex, currentAssistantMessage);
            }
          } 
          else if (event.type === 'permission_request') {
            setStatusMessage('Awaiting Action Approval...');
            currentAssistantMessage.permission_request = {
              id: event.id,
              name: event.name,
              arguments: event.arguments,
              status: 'pending'
            };
            updateMessageAt(msgIndex, currentAssistantMessage);
            setIsLoading(false);
            return; // Exit SSE read and wait for user button interaction
          }
          else if (event.type === 'error') {
            setStatusMessage('');
            currentAssistantMessage.content = `**Error:** ${event.content}`;
            updateMessageAt(msgIndex, currentAssistantMessage);
            setIsLoading(false);
          }
          else if (event.type === 'done') {
            setStatusMessage('');
            setIsLoading(false);
          }
        } catch (e) {
          console.error('Error parsing SSE line:', line, e);
        }
      }
    }
  };

  // Action Authorization - Approve
  const handleApprovePermission = async (msg, msgIndex) => {
    const req = msg.permission_request;
    if (!req) return;

    // 1. Update status in UI to approved
    const updatedMsg = { ...msg };
    updatedMsg.permission_request.status = 'approved';
    updateMessageAt(msgIndex, updatedMsg);

    setIsLoading(true);
    setStatusMessage(`Executing authorized operation: ${req.name}...`);

    try {
      const isFrappe = typeof frappe !== 'undefined';
      const fetchUrl = isFrappe 
        ? '/api/method/ai_assistant.ai_assistant.page.virgo.virgo.execute_approved_tool'
        : `${BACKEND_URL}/api/execute_approved_tool`;

      const headers = { 'Content-Type': 'application/json' };
      if (isFrappe) {
        headers['X-Frappe-CSRF-Token'] = frappe.csrf_token;
      }

      const response = await fetch(fetchUrl, {
        method: 'POST',
        headers: headers,
        body: JSON.stringify({
          tool_name: req.name,
          tool_args: req.arguments
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error ${response.status}`);
      }

      const rawResult = await response.json();
      let result = isFrappe ? rawResult.message : rawResult;

      // Extract details
      let observationStr = '';
      let plotUrl = null;
      if (result.error) {
        observationStr = `Error: ${result.error}`;
      } else {
        if (typeof result === 'object') {
          observationStr = JSON.stringify(result, null, 2);
          plotUrl = result.plot_url || null;
        } else {
          observationStr = String(result);
        }
      }

      // Add tool observation
      let tc = updatedMsg.tool_calls.find(t => t.id === req.id);
      if (!tc) {
        tc = {
          id: req.id,
          name: req.name,
          arguments: req.arguments,
          observation: '',
          plot_url: null
        };
        updatedMsg.tool_calls.push(tc);
      }
      tc.observation = observationStr;
      tc.plot_url = plotUrl;
      updateMessageAt(msgIndex, updatedMsg);

      // Resume generation loop
      await resumeAgentLoop(msgIndex, updatedMsg);

    } catch (error) {
      console.error('Approval execution error:', error);
      setStatusMessage('');
      updatedMsg.content = (updatedMsg.content || '') + `\n\n**System Error during approval:** ${error.message}`;
      updateMessageAt(msgIndex, updatedMsg);
      setIsLoading(false);
    }
  };

  // Action Authorization - Reject
  const handleRejectPermission = async (msg, msgIndex) => {
    const req = msg.permission_request;
    if (!req) return;

    const updatedMsg = { ...msg };
    updatedMsg.permission_request.status = 'rejected';

    // Append observation detailing denial
    let tc = updatedMsg.tool_calls.find(t => t.id === req.id);
    if (!tc) {
      tc = {
        id: req.id,
        name: req.name,
        arguments: req.arguments,
        observation: '',
        plot_url: null
      };
      updatedMsg.tool_calls.push(tc);
    }
    tc.observation = "Error: Permission denied by user.";
    updateMessageAt(msgIndex, updatedMsg);

    // Resume generation loop to let LLM respond to denial
    await resumeAgentLoop(msgIndex, updatedMsg);
  };

  // Resume agent loop with updated history and no prompt
  const resumeAgentLoop = async (msgIndex, updatedMsg) => {
    setIsLoading(true);
    setStatusMessage('Resuming execution loop...');

    // Take messages up to msgIndex (exclusive), build history
    const historyList = messages.slice(0, msgIndex);
    const historyPayload = buildHistoryPayload(historyList);

    // Append the current assistant message (with reasoning and tool calls)
    const currentAssistantMsgCopy = {
      role: 'assistant',
      content: updatedMsg.content || null,
      reasoning_content: updatedMsg.reasoning_content || undefined
    };
    if (updatedMsg.tool_calls && updatedMsg.tool_calls.length > 0) {
      currentAssistantMsgCopy.tool_calls = updatedMsg.tool_calls.map(tc => ({
        id: tc.id,
        type: 'function',
        function: { name: tc.name, arguments: tc.arguments }
      }));
    }
    historyPayload.push(currentAssistantMsgCopy);

    // Append tool responses
    if (updatedMsg.tool_calls && updatedMsg.tool_calls.length > 0) {
      for (const tc of updatedMsg.tool_calls) {
        historyPayload.push({
          role: 'tool',
          tool_call_id: tc.id,
          name: tc.name,
          content: tc.observation || ''
        });
      }
    }

    try {
      const isFrappe = typeof frappe !== 'undefined';
      const fetchUrl = isFrappe 
        ? '/api/method/ai_assistant.ai_assistant.page.virgo.virgo.run_ai_chat'
        : `${BACKEND_URL}/api/chat`;

      const headers = { 'Content-Type': 'application/json' };
      if (isFrappe) {
        headers['X-Frappe-CSRF-Token'] = frappe.csrf_token;
      }

      const response = await fetch(fetchUrl, {
        method: 'POST',
        headers: headers,
        body: JSON.stringify({
          history: historyPayload,
          api_key: apiKey
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error ${response.status}`);
      }

      await parseStream(response, msgIndex, updatedMsg);

    } catch (error) {
      console.error('Fetch error during resume:', error);
      setStatusMessage('');
      updatedMsg.content = (updatedMsg.content || '') + `\n\n**System Error during resume:** ${error.message}`;
      updateMessageAt(msgIndex, updatedMsg);
      setIsLoading(false);
    }
  };

  const renderMarkdown = (text) => {
    if (!text) return '';
    try {
      return { __html: marked.parse(text) };
    } catch (e) {
      return { __html: text };
    }
  };

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header">
        <div className="logo-section">
          <div className="logo-icon">V</div>
          <div>
            <h1>Virgo</h1>
            <span className="logo-subtitle">ERPNext Database Assistant</span>
          </div>
        </div>
        
        <div className="config-section">
          <div className="api-key-input-container">
            <Key size={14} className="input-icon" />
            <input
              type={showApiKey ? "text" : "password"}
              placeholder="API Key (Local Override)"
              value={apiKey}
              onChange={handleApiKeyChange}
              className="api-key-input"
            />
            <button 
              type="button" 
              onClick={() => setShowApiKey(!showApiKey)}
              className="toggle-key-btn"
            >
              {showApiKey ? <EyeOff size={14} /> : <Eye size={14} />}
            </button>
          </div>
        </div>
      </header>

      {/* Main Chat Area */}
      <main className="chat-main">
        <div className="messages-container">
          {messages.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon animate-pulse">
                <Sparkles size={32} />
              </div>
              <h3>Virgo Database & Server Assistant</h3>
              <p>
                Authorized to execute system scripts and database modifications with real-time approval. Ask me to update statuses, generate records, print reports, or run calculations.
              </p>
              
              <div className="suggestion-chips">
                <button onClick={() => handleSuggestionClick("List the database tables containing 'user' in their names.")} className="chip">
                  🔍 Find User tables
                </button>
                <button onClick={() => handleSuggestionClick("Update the state or name of dummy POS invoices to 'Cancelled'.")} className="chip">
                  ⚠️ Cancel POS Invoices (Write operation)
                </button>
                <button onClick={() => handleSuggestionClick("Run calculations: list the total invoice value by customer for this month.")} className="chip">
                  📊 Sales calculation
                </button>
                <button onClick={() => handleSuggestionClick("Plot a matplotlib line chart of total sales revenue trends.")} className="chip">
                  📈 Plot sales chart
                </button>
              </div>
            </div>
          ) : (
            messages.map((msg, index) => {
              const isLastMessage = index === messages.length - 1;
              return (
                <div key={index} className={`message-wrapper ${msg.role}`}>
                  <div className="message-header">
                    {msg.role === 'user' ? 'User Operator' : 'Virgo Assistant'}
                  </div>
                  
                  {msg.role === 'user' ? (
                    <div className="message-bubble">
                      <div className="markdown-body">
                        <p>{msg.content}</p>
                      </div>
                    </div>
                  ) : (
                    <div className="assistant-bubble-container">
                      {/* Workings Console containing thoughts, tool runs, and permission boxes */}
                      <WorkingsConsole 
                        reasoning={msg.reasoning_content}
                        toolCalls={msg.tool_calls}
                        permissionRequest={msg.permission_request}
                        isLive={isLoading && isLastMessage}
                        onApprove={() => handleApprovePermission(msg, index)}
                        onReject={() => handleRejectPermission(msg, index)}
                      />
                      
                      {/* Separate Final Answer card */}
                      {msg.content && (
                        <div className="assistant-final-response-card">
                          <div className="response-badge">
                            <Sparkles size={11} className="badge-sparkle-icon" />
                            <span>Virgo Response</span>
                          </div>
                          <div 
                            className="markdown-body" 
                            dangerouslySetInnerHTML={renderMarkdown(msg.content)} 
                          />
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })
          )}
          
          {/* Active status indicator */}
          {isLoading && statusMessage && (
            <div className="agent-status-indicator">
              <div className="spinner"></div>
              <span>{statusMessage}</span>
            </div>
          )}
          
          <div ref={messagesEndRef} />
        </div>

        {/* Input Form */}
        <div className="chat-input-container">
          <form onSubmit={handleSubmit} className="chat-input-form">
            <div className="chat-input-wrapper">
              <input
                type="text"
                placeholder={isLoading ? "Please wait for Virgo to complete..." : "Instruct Virgo (e.g. 'Update customer status to inactive')"}
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                className="chat-input"
                disabled={isLoading}
              />
            </div>
            <button 
              type="submit" 
              className="send-button"
              disabled={isLoading || !prompt.trim()}
            >
              <Send size={18} />
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}
