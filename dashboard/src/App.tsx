import { useState } from 'react';
import Sidebar from './components/Sidebar';
import Dashboard from './pages/Dashboard';
import Keywords from './pages/Keywords';
import Logs from './pages/Logs';

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');

  const renderContent = () => {
    switch (activeTab) {
      case 'dashboard': return <Dashboard />;
      case 'keywords': return <Keywords />;
      case 'logs': return <Logs />;
      default: return <Dashboard />;
    }
  };

  return (
    <div className="min-h-screen bg-[#f8fafc]">
      <Sidebar activeTab={activeTab} onTabChange={setActiveTab} />
      <main className="ml-[240px] p-8 min-h-screen transition-all duration-300" style={{ marginLeft: undefined }}>
        {renderContent()}
      </main>
    </div>
  );
}
