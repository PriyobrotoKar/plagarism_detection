import { useEffect, useState } from "react";
import { Link, Route, Routes } from "react-router-dom";
import { api, getToken, setToken } from "./api";
import Analyses from "./pages/Analyses";
import Overview from "./pages/Overview";
import PairView from "./pages/PairView";

function TokenBox() {
  const [value, setValue] = useState(getToken());
  const [ok, setOk] = useState<boolean | null>(null);
  useEffect(() => { api("/analyses").then(() => setOk(true)).catch(() => setOk(false)); }, []);
  return (
    <form className="token" onSubmit={(e) => { e.preventDefault(); setToken(value); location.reload(); }}>
      <input type="password" placeholder="instructor token" value={value} onChange={(e) => setValue(e.target.value)} />
      <button type="submit">Save</button>
      {ok === false && <span className="warn">not signed in</span>}
    </form>
  );
}

export default function App() {
  return (
    <>
      <header>
        <Link to="/" className="brand">codeplag</Link>
        <span className="sub">hybrid source-code similarity</span>
        <TokenBox />
      </header>
      <div className="disclaimer" role="note">
        <strong>Evidence, not verdicts.</strong> Scores show how similar two submissions are. Independent solutions to
        tightly specified problems can look alike: every flagged pair needs an instructor's review before any action.
      </div>
      <main>
        <Routes>
          <Route path="/" element={<Analyses />} />
          <Route path="/analyses/:id" element={<Overview />} />
          <Route path="/pairs/:id" element={<PairView />} />
        </Routes>
      </main>
    </>
  );
}
