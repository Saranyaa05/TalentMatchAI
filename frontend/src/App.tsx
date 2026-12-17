import React from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { LayoutShell } from "./components/LayoutShell";
import { SignInScreen } from "./components/SignInScreen";
import { RecruiterProvider, useRecruiter } from "./context/RecruiterContext";
import { CandidatesPage } from "./pages/CandidatesPage";
import { ComparePage } from "./pages/ComparePage";
import { EvaluationDetailPage } from "./pages/EvaluationDetailPage";
import { InterviewIntelligencePage } from "./pages/InterviewIntelligencePage";
import { JobsPage } from "./pages/JobsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ResumeScreeningPage } from "./pages/ResumeScreeningPage";
import { SettingsPage } from "./pages/SettingsPage";

const AppContent: React.FC = () => {
  const { recruiter } = useRecruiter();

  if (!recruiter) {
    return <SignInScreen />;
  }

  return (
    <LayoutShell>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/jobs" element={<JobsPage />} />
        <Route path="/resumes" element={<ResumeScreeningPage />} />
        <Route path="/candidates" element={<CandidatesPage />} />
        <Route path="/evaluations/:id" element={<EvaluationDetailPage />} />
        <Route path="/compare" element={<ComparePage />} />
        <Route path="/interviews" element={<InterviewIntelligencePage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Routes>
    </LayoutShell>
  );
};

export const App: React.FC = () => {
  return (
    <RecruiterProvider>
      <BrowserRouter>
        <AppContent />
      </BrowserRouter>
    </RecruiterProvider>
  );
};

export default App;
