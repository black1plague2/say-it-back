import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes, Link } from "react-router-dom";
import "./styles.css";
import { Shell } from "./components/Shell";
import { Landing } from "./screens/Landing";
import { Plans } from "./screens/Plans";
import { Review } from "./screens/Review";
import { Session } from "./screens/Session";
import { Replay } from "./screens/Replay";
import { ReportScreen } from "./screens/Report";
import { Evaluation } from "./screens/Evaluation";
import { Empty } from "./components/States";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<Landing />} />
          <Route path="plans" element={<Plans />} />
          <Route path="review/:planId" element={<Review />} />
          <Route path="session/:sid" element={<Session />} />
          <Route path="replay" element={<Replay />} />
          <Route path="report/:sid" element={<ReportScreen />} />
          <Route path="evaluation" element={<Evaluation />} />
          <Route path="*" element={<Empty title="Page not found"><Link to="/">Back to the start</Link></Empty>} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
