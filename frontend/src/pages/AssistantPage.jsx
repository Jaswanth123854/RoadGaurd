import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, ExternalLink, Loader2, Send, Sparkles } from 'lucide-react';
import { queryAssistant } from '../services/api';

const SUGGESTED_QUESTIONS = [
  'Which inspections have high severity damage?',
  'How many potholes have been detected?',
  'What are the most frequently detected road damages?',
  'Which road segments have the highest repair priority?',
  'What maintenance tasks are pending?',
  'Which road segments have a low condition score?',
  'Summarize the latest inspection',
  'Which damages have been repaired?',
  'Compare recent inspection statistics',
];

export default function AssistantPage() {
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text:
        'Hello! I am the RoadGuard AI Inspection Assistant. Ask me questions about your stored ' +
        'road damage inspections, potholes, road condition scores, repair priorities, road segments, ' +
        'or maintenance tasks. All answers come directly from live SQLite records.',
      references: [],
    },
  ]);

  const ask = async (qText) => {
    const trimmed = (qText || question).trim();
    if (!trimmed || loading) return;

    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setQuestion('');
    setLoading(true);
    try {
      const res = await queryAssistant(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          intent: res.intent,
          references: res.references || [],
          disclaimer: res.disclaimer,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: err?.response?.data?.detail || 'Failed to query inspection database.',
          references: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="card-surface p-5 space-y-3">
        <div className="flex items-center gap-2.5">
          <div className="rounded-xl bg-blue-600 p-2 text-white">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-base font-bold text-slate-900">AI Inspection Assistant</h3>
            <p className="text-xs text-slate-500">
              Secure, database-grounded analytical assistant (works offline with zero external API keys).
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {SUGGESTED_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => ask(q)}
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:border-blue-200 hover:text-blue-700 transition"
            >
              <Sparkles className="h-3 w-3 text-blue-500" />
              {q}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation Box */}
      <div className="card-surface flex flex-col h-[500px]">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.map((msg, idx) => (
            <div
              key={idx}
              className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-2xl rounded-2xl px-4 py-3 text-sm whitespace-pre-line ${
                  msg.role === 'user'
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-900 border border-slate-200/80'
                }`}
              >
                <p className="leading-relaxed">{msg.text}</p>
                {msg.references?.length > 0 && (
                  <div className="mt-2.5 pt-2 border-t border-slate-200/80 flex flex-wrap gap-1.5">
                    {msg.references.map((ref, rIdx) => (
                      <Link
                        key={rIdx}
                        to={ref.link}
                        className="inline-flex items-center gap-1 rounded-lg bg-white border border-slate-200 px-2.5 py-1 text-xs font-semibold text-blue-700 hover:bg-blue-50"
                      >
                        {ref.label}
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-blue-600" /> Querying stored records...
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask();
          }}
          className="border-t border-slate-200 p-3 sm:p-4 flex gap-2"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about high-severity inspections, potholes, road condition, or tasks..."
            className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm focus:bg-white focus:border-blue-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            <span className="hidden sm:inline">Ask</span>
          </button>
        </form>
      </div>
    </div>
  );
}
