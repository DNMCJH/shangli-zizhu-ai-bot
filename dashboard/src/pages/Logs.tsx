import { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, ResponsiveContainer } from 'recharts';
import { RefreshCw, Filter, AlertTriangle } from 'lucide-react';
import { getLogs, type MessageLog } from '../api';

export default function Logs() {
  const [logs, setLogs] = useState<MessageLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterLowScore, setFilterLowScore] = useState(false);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  useEffect(() => { loadData(); }, [filterLowScore]);

  const loadData = async () => {
    setLoading(true);
    try {
      const data = await getLogs(50, filterLowScore);
      setLogs(data);
    } finally {
      setLoading(false);
    }
  };

  // 生成近7天评分趋势数据
  const trendData = logs.slice(0, 20).reverse().map((log) => ({
    time: new Date(log.created_at).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
    准确性: log.score_accuracy || 0,
    礼貌度: log.score_politeness || 0,
    综合: log.score_total || 0,
  }));

  return (
    <div className="space-y-6 animate-fade-in-up">
      {/* 标题栏 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">日志与评分</h1>
          <p className="text-sm text-slate-400 mt-1">查看所有交互记录及 AI 质量评估</p>
        </div>
        <div className="flex gap-3">
          <button onClick={() => setFilterLowScore(!filterLowScore)}
            className={`px-4 py-2 border rounded-xl text-sm font-medium transition-all flex items-center gap-2
              ${filterLowScore ? 'bg-red-50 border-red-200 text-red-600' : 'border-slate-200 text-slate-600 hover:bg-slate-50'}`}>
            <Filter size={14} />
            仅低分
          </button>
          <button onClick={loadData}
            className="px-4 py-2 bg-white border border-slate-200 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-50 transition-colors flex items-center gap-2">
            <RefreshCw size={14} />刷新
          </button>
        </div>
      </div>

      {/* 趋势图 */}
      {!filterLowScore && logs.length > 0 && (
        <div className="bg-white rounded-2xl p-5 border border-slate-100">
          <h3 className="text-sm font-semibold text-slate-600 mb-4">近期评分趋势</h3>
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={trendData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="time" fontSize={11} tick={{ fill: '#94a3b8' }} />
              <YAxis domain={[0, 10]} fontSize={11} tick={{ fill: '#94a3b8' }} />
              <RechartsTooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
              <Line type="monotone" dataKey="准确性" stroke="#2563eb" strokeWidth={2.5} dot={false} />
              <Line type="monotone" dataKey="礼貌度" stroke="#10b981" strokeWidth={2.5} dot={false} />
              <Line type="monotone" dataKey="综合" stroke="#f59e0b" strokeWidth={2.5} dot r={3} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* 日志表格 */}
      <div className="bg-white rounded-2xl border border-slate-100 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50/80">
              <th className="text-left px-6 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider w-36">时间</th>
              <th className="text-left px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider">用户消息</th>
              <th className="text-left px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider max-w-xs">AI 回复</th>
              <th className="text-center px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider w-24">准确性</th>
              <th className="text-center px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider w-24">礼貌度</th>
              <th className="text-center px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider w-28">综合</th>
              <th className="text-center px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider w-20">预警</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50">
            {loading ? (
              <tr><td colSpan={7} className="py-16 text-center"><div className="w-8 h-8 border-3 border-blue-500/30 border-t-blue-500 rounded-full animate-spin mx-auto" /></td></tr>
            ) : logs.length === 0 ? (
              <tr><td colSpan={7} className="py-16 text-center text-slate-300"><p>暂无记录</p></td></tr>
            ) : (
              logs.map((log) => {
                const isExpanded = expandedId === log.id;
                return (
                  <>
                    <tr key={log.id}
                      className={`hover:bg-slate-50/50 transition-colors cursor-pointer ${isExpanded ? 'bg-blue-50/30' : ''}`}
                      onClick={() => setExpandedId(isExpanded ? null : log.id)}>
                      <td className="px-6 py-3.5 text-xs text-slate-400 whitespace-nowrap">
                        {new Date(log.created_at).toLocaleString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                      </td>
                      <td className="px-4 py-3.5">
                        <p className="text-sm text-slate-700 truncate max-w-[240px]">{log.user_message}</p>
                      </td>
                      <td className="px-4 py-3.5">
                        <p className="text-sm text-slate-500 truncate max-w-xs">{log.ai_reply}</p>
                      </td>
                      <td className="px-4 py-3.5 text-center">
                        <span className={`text-sm font-bold ${log.score_accuracy >= 7 ? 'text-emerald-600' : log.score_accuracy >= 5 ? 'text-amber-600' : 'text-red-500'}`}>
                          {log.score_accuracy > 0 ? log.score_accuracy : '-'}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 text-center">
                        <span className={`text-sm font-bold ${log.score_politeness >= 7 ? 'text-emerald-600' : log.score_politeness >= 5 ? 'text-amber-600' : 'text-red-500'}`}>
                          {log.score_politeness > 0 ? log.score_politeness : '-'}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 text-center">
                        <span className={`inline-flex items-center justify-center min-w-[40px] px-2 py-0.5 rounded-full text-xs font-bold
                          ${log.score_total >= 7 ? 'bg-emerald-50 text-emerald-700' : log.score_total >= 5 ? 'bg-amber-50 text-amber-700' : log.score_total > 0 ? 'bg-red-50 text-red-700' : 'bg-slate-100 text-slate-400'}`}>
                          {log.score_total > 0 ? log.score_total : '关键词'}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 text-center">
                        {log.need_intervention === 1 && (
                          <AlertTriangle size={16} className="text-red-500 mx-auto" />
                        )}
                      </td>
                    </tr>
                    {/* 展开详情行 */}
                    {isExpanded && (
                      <tr key={`${log.id}-detail`}>
                        <td colSpan={7} className="px-6 py-4 bg-blue-50/20 border-b border-blue-100/50">
                          <div className="grid grid-cols-2 gap-6">
                            <div>
                              <p className="text-xs font-medium text-slate-400 mb-1.5">完整用户消息</p>
                              <p className="text-sm text-slate-700 bg-white rounded-lg p-3">{log.user_message}</p>
                            </div>
                            <div>
                              <p className="text-xs font-medium text-slate-400 mb-1.5">完整 AI 回复</p>
                              <p className="text-sm text-slate-700 bg-white rounded-lg p-3 whitespace-pre-wrap">{log.ai_reply}</p>
                            </div>
                            <div className="col-span-2">
                              <p className="text-xs font-medium text-slate-400 mb-1.5">评分理由</p>
                              <p className="text-sm text-slate-600 bg-white rounded-lg p-3">{log.score_reason || '（关键词回复，未评分）'}</p>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
