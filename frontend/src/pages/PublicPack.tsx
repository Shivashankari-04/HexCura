import { useQuery } from "@tanstack/react-query";
import { HeartPulse } from "lucide-react";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { PackView } from "../components/PatientPanels";
import { ErrorBox, Skeleton } from "../components/ui";
import { api } from "../lib/api";

const NAMES: Record<string, string> = { en: "English", hi: "हिन्दी", te: "తెలుగు", ta: "தமிழ்" };

/** Patient-facing page opened from the QR code. No login; only first name + plain-language plan. */
export default function PublicPack() {
  const { token } = useParams();
  const [lang, setLang] = useState<string | undefined>();
  const q = useQuery({ queryKey: ["pack", token, lang], queryFn: () => api(`/public/pack/${token}${lang ? `?lang=${lang}` : ""}`) });
  return (
    <div className="mx-auto max-w-2xl p-4">
      <div className="mb-4 flex items-center gap-2 font-bold text-brand-700"><HeartPulse /> HexCura</div>
      {q.isLoading ? <Skeleton className="h-64" /> : q.error ? <ErrorBox error={q.error} /> : (
        <div className="card p-5">
          <div className="no-print mb-3 flex flex-wrap gap-1.5">
            {q.data.available.map((l: string) => <button key={l} className={`btn ${q.data.language === l ? "btn-primary" : ""}`} onClick={() => setLang(l)}>{NAMES[l]}</button>)}
          </div>
          <PackView pack={{ ...q.data, qr_url: undefined }} />
        </div>
      )}
    </div>
  );
}
