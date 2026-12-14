import type { Metadata } from "next";
import Link from "next/link";

import { unlockResearch } from "@/app/research/actions";
import { hasResearchAccess } from "@/lib/research-gate";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Cercetare",
  robots: { index: false, follow: false },
};

const FOLDERS = [
  {
    href: "/research/1",
    number: "1",
    title: "Exemplul Pix4D",
    text: "Trei cadre dintr-un set public cu DJI Mavic 3 Multispectral, pe orz. Ce putem citi din ele.",
    pages: ["Un singur raport"],
  },
  {
    href: "/research/2",
    number: "2",
    title: "Zborul de test",
    text: "Primul zbor al nostru deasupra câmpului de la centrul de cercetare, analizat programatic.",
    pages: [
      "2.1 Unde suntem",
      "2.2 Raportul complet",
      "2.3 Programe pentru hărți",
      "2.4 Plante, buruieni și microparcele",
    ],
  },
];

export default async function ResearchPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  if (!(await hasResearchAccess())) {
    const params = await searchParams;
    return <Gate wrong={params.error === "1"} />;
  }
  return (
    <div className="research">
      <p className="eyebrow">Note de lucru</p>
      <h1>Cercetări</h1>
      <p className="lede">Fiecare cercetare e un dosar separat. Deschide-l pe cel de care ai nevoie.</p>
      <ul className="folders">
        {FOLDERS.map((f) => (
          <li key={f.href}>
            <Link href={f.href} className="folder">
              <span className="folder-tab">Cercetarea nr. {f.number}</span>
              <span className="folder-body">
                <strong>{f.title}</strong>
                <span>{f.text}</span>
                <span className="folder-pages">
                  {f.pages.map((p) => (
                    <span key={p}>{p}</span>
                  ))}
                </span>
                <span className="folder-open">Deschide →</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Gate({ wrong }: { wrong: boolean }) {
  return (
    <div className="research">
      <p className="eyebrow">Note de lucru</p>
      <h1>Cercetare</h1>
      <p className="lede">Notele astea nu sunt pe paginile publice. Introdu PIN-ul din patru cifre.</p>
      <form className="pin-form" action={unlockResearch}>
        <label htmlFor="pin">PIN</label>
        <input
          id="pin"
          name="pin"
          type="password"
          inputMode="numeric"
          autoComplete="off"
          minLength={4}
          maxLength={4}
          pattern="[0-9]{4}"
          required
        />
        <button type="submit">Deschide</button>
      </form>
      {wrong ? (
        <p className="pin-error" role="alert">
          PIN-ul nu este recunoscut.
        </p>
      ) : null}
    </div>
  );
}
