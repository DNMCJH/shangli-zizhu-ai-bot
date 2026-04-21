import { useState } from 'react';
import { LayoutDashboard, Tags, ScrollText, Activity } from 'lucide-react';

interface SidebarProps {
  activeTab: string;
  onTabChange: (tab: string) => void;
}

const navItems = [
  { id: 'dashboard', label: '仪表盘', icon: LayoutDashboard },
  { id: 'keywords', label: '关键词管理', icon: Tags },
  { id: 'logs', label: '日志与评分', icon: ScrollText },
];

export default function Sidebar({ activeTab, onTabChange }: SidebarProps) {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <aside className="fixed left-0 top-0 h-screen bg-[#1e293b] text-white flex flex-col z-50 transition-all duration-300"
      style={{ width: collapsed ? '68px' : '240px' }}>
      
      {/* Logo 区域 */}
      <div className="flex items-center gap-3 px-5 h-16 border-b border-white/10 shrink-0">
        <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center shrink-0 text-sm font-bold">
          上
        </div>
        {!collapsed && (
          <span className="font-semibold tracking-wide text-sm animate-fade-in-up">上理资助</span>
        )}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="ml-auto w-7 h-7 rounded-md hover:bg-white/10 flex items-center justify-center transition-colors shrink-0"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
            <path d={collapsed ? "M13 17l5-5-5-5M6 12h12" : "M11 17l-5-5 5-5M18 12H6"} />
          </svg>
        </button>
      </div>

      {/* 导航项 */}
      <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onTabChange(item.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-[13px] font-medium transition-all duration-200 group
                ${isActive 
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/25' 
                  : 'text-slate-300 hover:bg-white/8 hover:text-white'}`}
            >
              <Icon size={19} className="shrink-0" />
              {!collapsed && <span className="animate-fade-in-up">{item.label}</span>}
            </button>
          );
        })}
      </nav>

      {/* 底部状态 */}
      <div className="px-4 py-4 border-t border-white/10 shrink-0">
        {!collapsed && (
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Activity size={12} className="text-green-400 animate-pulse" />
            <span>系统运行中</span>
          </div>
        )}
      </div>
    </aside>
  );
}
