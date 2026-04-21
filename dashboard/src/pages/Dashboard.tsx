import { useEffect, useState } from 'react';
import { MessageSquare, Bot, Star, AlertTriangle, TrendingUp } from 'lucide-react';
import { getStats, getLogs } from '../api';
import type { Stats, MessageLog } from '../types';

function StatCard({ icon: Icon, label, value, sub, color }: {
  icon: React.ElementType; label: string; value: string | number; sub?: string; color: string;
}) {
  return (
    <div className="bg-white rounded-2xl p-5 border border-slate-100 hover:shadow-lg transition-all duration-300 group">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">{label}</p>
          <p className="text-3xl font-bold mt-1 text-slate-800" style={{ color }}>{value}</p>
          {sub && <p className="text-xs text-slate-400 mt-1 flex items-center gap-1"><TrendingUp size={11} />{sub}</p>}
        </div>
        <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${color} bg-opacity-10`}>
          <Icon size={20} style={{ color }} />
        </div>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [logs, setLogs] = useState<MessageLog[]>([]);
  const [loading, setLoading] = useState(true);

  const refreshData = async () => {
    try {
      const [s, l] = await Promise.all([getStats(), getLogs(15)]);
      setStats(s);
      setLogs(l);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refreshData(); }, []);

  if (loading) return (
    <div className="flex items-center justify-center h-[60vh]">
      <div className="w-8 h-8 border-3 border-blue-500/30 border-t-blue-500 rounded-full animate-spin" />
    </div>
  );

  return (
    <div className="space-y-6 animate-fade-in-up">
      {/* 页面标题 */}
      <div>
        <h1 className="text-2xl font-bold text-slate-800">仪表盘</h1>
        <p className="text-sm text-slate-400 mt-1">上理资助 AI 助手运行概况</p>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-4 gap-5">
        <StatCard icon={MessageSquare} label="今日消息" value={stats?.total_messages ?? 0}
          color="#2563eb" sub="条用户消息" />
        <StatCard icon={Bot} label="AI 回复数" value={stats?.ai_replies ?? 0}
          color="#10b981" sub="DeepSeek 处理" />
        <StatCard icon={Star} label="平均评分" value={(stats?.avg_score ?? 0).toFixed(1)}
          color="#f59e0b" sub="满分 10 分" />
        <StatCard icon={AlertTriangle} label="低分预警" value={stats?.low_score_warnings ?? 0}
          color="#ef4444" sub="需人工介入" />
      </div>

      {/* 最近消息流 */}
      <div className="bg-white rounded-2xl border border-slate-100 overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <h2 className="font-semibold text-slate-700">最近交互记录</h2>
          <button onClick={refreshData}
            className="text-xs px-3 py-1.5 bg-slate-50 hover:bg-slate-100 rounded-lg text-slate-500 transition-colors">
            刷新
          </button>
        </div>
        <div className="divide-y divide-slate-50">
          {logs.length === 0 ? (
            <div className="py-16 text-center text-slate-300">
              <MessageSquare size={40} className="mx-auto mb-3 opacity-30" />
              <p>暂无交互记录</p>
              <p className="text-xs mt-1">等待公众号用户发送消息...</p>
            </div>
          ) : (
            logs.map((log) => (
              <div key={log.id} className="px-6 py-4 hover:bg-slate-50/50 transition-colors">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1.5">
                      <span className="text-[11px] px-2 py-0.5 bg-blue-50 text-blue-600 rounded-md font-medium">用户</span>
                      <span className="text-xs text-slate-400 truncate">{log.user_message}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] px-2 py-0.5 bg-green-50 text-green-600 rounded-md font-medium">AI</span>
                      <span className="text-xs text-slate-500 truncate">{log.ai_reply}</span>
                    </div>
                  </div>
                  <div className="shrink-0 flex flex-col items-end gap-1">
                    {log.score_total > 0 && (
                      <span className={`text-xs font-semibold px-2 py-0.5 rounded-full
                        ${(log.score_total as number) >= 7 ? 'bg-emerald-50 text-emerald-600' :
                          (log.score_total as number) >= 5 ? 'bg-amber-50 text-amber-600' : 'bg-red-50 text-red-600'}`}>
                        {(log.score_total as number).toFixed(1)}分
                      </span>
                    )}
                    <span className="text-[10px] text-slate-300">{new Date(log.created_at).toLocaleTimeString()}</span>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
