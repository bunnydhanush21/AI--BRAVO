'use client';

import { useState } from 'react';
import { Navigation } from '@/components/layout/Navigation';
import { DashboardModule } from '@/components/dashboard/DashboardModule';
import { MarketsModule } from '@/components/markets/MarketsModule';
import { RiskModule } from '@/components/risk/RiskModule';
import { AIModule } from '@/components/ai/AIModule';
import { AnalysisModule } from '@/components/analysis/AnalysisModule';
import { NewsModule } from '@/components/news/NewsModule';
import { FundamentalsModule } from '@/components/fundamentals/FundamentalsModule';
import { SentimentModule } from '@/components/sentiment/SentimentModule';
import { JournalModule } from '@/components/journal/JournalModule';
import { StrategyModule } from '@/components/strategy/StrategyModule';
import { BacktestModule } from '@/components/backtest/BacktestModule';
import { AITrainingModule } from '@/components/training/AITrainingModule';
import { SettingsModule } from '@/components/settings/SettingsModule';
import { TelegramDashboardModule } from '@/components/telegram/TelegramDashboard';

export default function Home() {
  const [activeTab, setActiveTab] = useState('dashboard');

  const renderContent = () => {
    switch (activeTab) {
      case 'dashboard':
        return <DashboardModule />;
      case 'markets':
        return <MarketsModule />;
      case 'analysis':
        return <AnalysisModule />;
      case 'ai':
        return <AIModule />;
      case 'risk':
        return <RiskModule />;
      case 'news':
        return <NewsModule />;
      case 'fundamentals':
        return <FundamentalsModule />;
      case 'sentiment':
        return <SentimentModule />;
      case 'journal':
        return <JournalModule />;
      case 'strategy':
        return <StrategyModule />;
      case 'backtest':
        return <BacktestModule />;
      case 'training':
        return <AITrainingModule />;
      case 'settings':
        return <SettingsModule />;
      case 'telegram':
        return <TelegramDashboardModule />;
      default:
        return <DashboardModule />;
    }
  };

  return (
    <main className="flex-1 flex flex-col">
      <Navigation activeTab={activeTab} setActiveTab={setActiveTab} />
      <div className="flex-1 overflow-y-auto w-full max-w-[1600px] mx-auto p-4">
        {renderContent()}
      </div>
    </main>
  );
}
