import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import Home from './pages/Home.tsx';
import Setup from './pages/Setup.tsx';
import EndUserGuide from './pages/EndUserGuide.tsx';
import DeveloperGuide from './pages/DeveloperGuide.tsx';

export default function App() {
  return (
    <Router>
      <div className="min-h-screen flex flex-col">
        <header className="bg-gray-800 text-white p-4">
          <nav className="flex gap-4">
            <Link to="/">Home</Link>
            <Link to="/setup">Setup</Link>
            <Link to="/end-user">End User Guide</Link>
            <Link to="/developer">Developer Guide</Link>
          </nav>
        </header>
        <main className="flex-1 p-4">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/setup" element={<Setup />} />
            <Route path="/end-user" element={<EndUserGuide />} />
            <Route path="/developer" element={<DeveloperGuide />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
}
