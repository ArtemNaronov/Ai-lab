import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { SpellcheckPage } from "./pages/Spellcheck";
import { SchedulePage } from "./pages/Schedule";
import { PdfExtractPage } from "./pages/PdfExtract";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="spellcheck" replace />} />
        <Route path="spellcheck" element={<SpellcheckPage />} />
        <Route path="schedule" element={<SchedulePage />} />
        <Route path="pdf-extract" element={<PdfExtractPage />} />
      </Route>
    </Routes>
  );
}
