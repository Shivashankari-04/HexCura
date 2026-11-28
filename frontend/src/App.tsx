import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { useAuth } from "./lib/auth";
import Admin from "./pages/Admin";
import Audit from "./pages/Audit";
import Capacity from "./pages/Capacity";
import Dashboard from "./pages/Dashboard";
import Equity from "./pages/Equity";
import Followups from "./pages/Followups";
import Login from "./pages/Login";
import ModelCard from "./pages/ModelCard";
import PatientDetail from "./pages/PatientDetail";
import PatientPortal from "./pages/PatientPortal";
import PublicPack from "./pages/PublicPack";
import Reviews from "./pages/Reviews";
import Worklist from "./pages/Worklist";

function Protected({ children }: { children: JSX.Element }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "patient") return <Navigate to="/patient-portal" replace />;
  return children;
}

function PatientProtected({ children }: { children: JSX.Element }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== "patient") return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/p/:token" element={<PublicPack />} />
      <Route path="/patient-portal" element={<PatientProtected><PatientPortal /></PatientProtected>} />
      <Route element={<Protected><Layout /></Protected>}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/worklist" element={<Worklist />} />
        <Route path="/patients/:id" element={<PatientDetail />} />
        <Route path="/reviews" element={<Reviews />} />
        <Route path="/followups" element={<Followups />} />
        <Route path="/capacity" element={<Capacity />} />
        <Route path="/equity" element={<Equity />} />
        <Route path="/audit" element={<Audit />} />
        <Route path="/model" element={<ModelCard />} />
        <Route path="/admin" element={<Admin />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
