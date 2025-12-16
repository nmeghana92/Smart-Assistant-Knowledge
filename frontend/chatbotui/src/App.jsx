import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';

// ✅ Custom Markdown renderer with styled components
const MarkdownRenderer = ({ text }) => (
  <ReactMarkdown
    components={{
      strong: ({ node, ...props }) => (
        <span className="text-green-400 font-bold" {...props} />
      ),
      p: ({ node, ...props }) => (
        <p className="text-white leading-relaxed" {...props} />
      ),
      li: ({ node, ...props }) => (
        <li className="list-disc list-inside text-white" {...props} />
      ),
    }}
  >
    {text}
  </ReactMarkdown>
);

const App = () => {
  const [message, setMessage] = useState('');
  const [chatHistory, setChatHistory] = useState([]);
  const [isChatActive, setIsChatActive] = useState(true);
  const [loading, setLoading] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const chatContainerRef = useRef(null);

  // Auto-scroll on new messages
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [chatHistory]);

  // Generate new conversation ID if not set
  useEffect(() => {
    if (!conversationId) {
      setConversationId(Date.now().toString());
    }
  }, [conversationId]);

  // Function to send a message
  const sendMessage = async (event) => {
    event.preventDefault();

    if (message.trim() === '') return;

    setLoading(true);
    setChatHistory((prevHistory) => [
      ...prevHistory,
      { sender: 'user', text: message },
    ]);

    try {
      const response = await fetch(`http://localhost:8000/chat/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message,
          conversation_id: conversationId,
        }),
      });

      if (!response.ok) {
        throw new Error('Error with API request');
      }

      const data = await response.json();

      if (data && data.response) {
        setChatHistory((prevHistory) => [
          ...prevHistory,
          { sender: 'ai', text: data.response },
        ]);
      } else {
        setChatHistory((prevHistory) => [
          ...prevHistory,
          { sender: 'ai', text: '⚠️ Sorry, I did not receive a proper response. Please try again.' },
        ]);
      }
      setMessage('');
    } catch (error) {
      console.error('Error:', error);
      setChatHistory((prevHistory) => [
        ...prevHistory,
        { sender: 'ai', text: '❌ Error: Could not connect to the server. Please check your backend.' },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-gradient-to-r from-indigo-900 via-purple-900 to-pink-900 min-h-screen flex justify-center items-center p-4 font-sans">
      <div className="w-full max-w-4xl h-[90vh] bg-zinc-900/80 backdrop-blur-md rounded-2xl shadow-2xl p-6 flex flex-col">
        {/* Header */}
        <div className="flex justify-center items-center mb-4">
          <h1 className="text-3xl text-white font-extrabold tracking-wide">✨ SMART KNOWLEDGE ASSISTANT ✨</h1>
        </div>


        {/* Chat container */}
        <div
          ref={chatContainerRef}
          className="flex-1 overflow-y-auto space-y-4 mb-4 p-4 border border-zinc-800 rounded-lg bg-zinc-800/50"
        >
          {chatHistory.map((msg, index) => (
            <div
              key={index}
              className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-xs p-3 rounded-lg ${
                  msg.sender === 'user'
                    ? 'bg-blue-600 text-white'
                    : 'bg-zinc-700 text-white'
                }`}
              >
                {msg.sender === 'ai' ? (
                  <MarkdownRenderer text={msg.text} />  // ✅ Markdown for AI
                ) : (
                  msg.text
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="max-w-xs p-3 rounded-lg bg-gray-900 text-white animate-pulse">
                AI is typing...
              </div>
            </div>
          )}
        </div>

        {/* Input box */}
        {isChatActive && (
          <form onSubmit={sendMessage} className="flex flex-col sm:flex-row items-center sm:space-x-2">
            <input
              type="text"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              className="w-full p-2 border border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 bg-zinc-950 text-white text-sm sm:text-base"
              placeholder="Type your message..."
            />
            <button
              type="submit"
              className="bg-blue-500 hover:bg-blue-600 text-white py-2 px-4 rounded-lg text-sm sm:text-base disabled:opacity-50"
              disabled={loading || !message.trim()}
            >
              Send
            </button>
          </form>
        )}
      </div>
    </div>
  );
};

export default App;
