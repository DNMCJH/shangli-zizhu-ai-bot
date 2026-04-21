import { useEffect, useState } from 'react';
import { Plus, Trash2, RefreshCw, CheckCircle, XCircle } from 'lucide-react';
import { getKeywords, reloadKeywords, type KeywordRule } from '../api';

export default function Keywords() {
  const [rules, setRules] = useState<KeywordRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);
  const [newRule, setNewRule] = useState({ keywords: [''], reply: '', mode: 'fuzzy' as 'exact' | 'fuzzy' });
  const [saving, setSaving] = useState(false);

  const fetchRules = async () => {
    try {
      const data = await getKeywords();
      setRules(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchRules(); }, []);

  const handleReload = async () => {
    setSaving(true);
    await reloadKeywords();
    await fetchRules();
    setSaving(false);
  };

  const handleAdd = async () => {
    if (!newRule.reply || !newRule.keywords[0]) return;
    
    // 直接写入后端 API（这里简化为本地状态更新）
    // 实际应调用 POST /api/keywords 接口
    const rule: KeywordRule = {
      keywords: newRule.keywords.filter(k => k.trim()),
      reply: newRule.reply,
      mode: newRule.mode,
      enabled: true,
    };
    setRules([...rules, rule]);
    setShowAddModal(false);
    setNewRule({ keywords: [''], reply: '', mode: 'fuzzy' });
  };

  const toggleRule = (index: number) => {
    const updated = [...rules];
    updated[index] = { ...updated[index], enabled: !updated[index].enabled };
    setRules(updated);
  };

  if (loading) return <div className="flex justify-center py-20"><div className="w-8 h-8 border-3 border-blue-500/30 border-t-blue-500 rounded-full animate-spin" /></div>;

  return (
    <div className="space-y-6 animate-fade-in-up">
      {/* 标题栏 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">关键词管理</h1>
          <p className="text-sm text-slate-400 mt-1">配置自动回复规则，优先级高于 AI 回复</p>
        </div>
        <div className="flex gap-3">
          <button onClick={handleReload} disabled={saving}
            className="px-4 py-2 bg-white border border-slate-200 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-50 transition-colors flex items-center gap-2 disabled:opacity-50">
            <RefreshCw size={14} className={saving ? 'animate-spin' : ''} />
            热加载
          </button>
          <button onClick={() => setShowAddModal(true)}
            className="px-4 py-2 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl text-sm font-medium hover:shadow-lg shadow-blue-600/20 transition-all flex items-center gap-2">
            <Plus size={14} />新增规则
          </button>
        </div>
      </div>

      {/* 规则列表 */}
      <div className="bg-white rounded-2xl border border-slate-100 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50/80">
              <th className="text-left px-6 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider w-16">状态</th>
              <th className="text-left px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider">关键词</th>
              <th className="text-left px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider">回复内容</th>
              <th className="text-left px-4 py-3.5 text-xs font-semibold text-slate-500 uppercase tracking-wider w-24">匹配模式</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50">
            {rules.map((rule, i) => (
              <tr key={i} className={`hover:bg-slate-50/50 transition-colors ${!rule.enabled ? 'opacity-50' : ''}`}>
                <td className="px-6 py-4">
                  <button onClick={() => toggleRule(i)} className="transition-colors">
                    {rule.enabled
                      ? <CheckCircle size={18} className="text-emerald-500" />
                      : <XCircle size={18} className="text-slate-300" />}
                  </button>
                </td>
                <td className="px-4 py-4">
                  <div className="flex flex-wrap gap-1.5">
                    {rule.keywords.map((kw) => (
                      <span key={kw} className="px-2.5 py-1 bg-blue-50 text-blue-700 rounded-lg text-xs font-mono font-medium">
                        {kw}
                      </span>
                    ))}
                  </div>
                </td>
                <td className="px-4 py-4 max-w-md">
                  <p className="text-sm text-slate-600 line-clamp-2">{rule.reply}</p>
                </td>
                <td className="px-4 py-4">
                  <span className={`text-[11px] px-2 py-1 rounded-md font-medium
                    ${rule.mode === 'exact'
                      ? 'bg-purple-50 text-purple-600'
                      : 'bg-cyan-50 text-cyan-600'}`}>
                    {rule.mode === 'exact' ? '精确' : '模糊'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {rules.length === 0 && (
          <div className="py-12 text-center text-slate-300"><p>暂无关键词规则</p></div>
        )}
      </div>

      {/* 新增弹窗 */}
      {showAddModal && (
        <>
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm z-40" onClick={() => setShowAddModal(false)} />
          <div className="fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 bg-white rounded-2xl p-6 w-[520px] shadow-2xl z-50 animate-fade-in-up">
            <h3 className="text-lg font-bold text-slate-800 mb-4">新增关键词规则</h3>
            
            <label className="block mb-3">
              <span className="text-xs font-medium text-slate-500 mb-1 block">关键词（每行一个）</span>
              <input
                value={newRule.keywords.join('\n')}
                onChange={(e) => setNewRule({ ...newRule, keywords: e.target.value.split('\n') })}
                placeholder="例如：&#10;资助&#10;助学金"
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm focus:border-blue-400 focus:ring-2 focus:ring-blue-100 outline-none transition-all"
              />
            </label>

            <label className="block mb-3">
              <span className="text-xs font-medium text-slate-500 mb-1 block">回复内容</span>
              <textarea
                value={newRule.reply}
                onChange={(e) => setNewRule({ ...newRule, reply: e.target.value })}
                rows={3}
                placeholder="输入匹配到关键词时自动回复的内容..."
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm resize-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100 outline-none"
              />
            </label>

            <label className="block mb-5">
              <span className="text-xs font-medium text-slate-500 mb-1 block">匹配模式</span>
              <div className="flex gap-3">
                {(['exact', 'fuzzy'] as const).map((m) => (
                  <button key={m} onClick={() => setNewRule({ ...newRule, mode: m })}
                    className={`px-4 py-2 rounded-lg text-sm font-medium transition-all
                      ${(newRule.mode as string) === m
                        ? 'bg-blue-600 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}>
                    {m === 'exact' ? '精确匹配' : '模糊匹配'}
                  </button>
                ))}
              </div>
            </label>

            <div className="flex justify-end gap-3">
              <button onClick={() => setShowAddModal(false)}
                className="px-4 py-2 text-sm text-slate-500 hover:text-slate-700 transition-colors">取消</button>
              <button onClick={handleAdd}
                className="px-5 py-2 bg-blue-600 text-white rounded-xl text-sm font-medium hover:bg-blue-700 transition-colors">添加</button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
