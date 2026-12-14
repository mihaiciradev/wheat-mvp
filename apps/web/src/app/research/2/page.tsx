import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { hasResearchAccess } from "@/lib/research-gate";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Cercetare 2",
  robots: { index: false, follow: false },
};

const PAGES = [
  {
    href: "/research/2/stadiu.html",
    title: "Unde suntem",
    text: "Pe scurt: scopul, ce am reușit, ce nu și planul următor.",
  },
  {
    href: "/research/2/raport.html",
    title: "Raportul complet",
    text: "Ce a făcut programul cu pozele dronei, ce a măsurat, ce nu a putut și ce e de refăcut sau de cerut.",
  },
  {
    href: "/research/2/programe_cartografiere.html",
    title: "Programe pentru hărți",
    text: "DJI Terra și OpenDroneMap: ce face fiecare, cât costă și ce ne trebuie.",
  },
  {
    href: "/research/2/microparcele.html",
    title: "Plante, buruieni și microparcele",
    text: "Numărarea plantelor, suprafața de frunze fără buruieni și comparația între parcele.",
  },
];

export default async function ResearchTwoPage() {
  if (!(await hasResearchAccess())) {
    redirect("/research");
  }
  return (
    <div className="research">
      <p>
        <Link href="/research">← Toate cercetările</Link>
      </p>
      <p className="eyebrow">Cercetarea nr. 2</p>
      <h1>Zborul de test cu drona multispectrală.</h1>
      <p className="lede">
        Am analizat programatic, fără inteligență artificială, zborul de test făcut la centrul de
        cercetare, ca să stabilim cum trebuie zburat și prelucrat pentru fenotiparea pe parcele.
      </p>
      <ul className="research-index">
        {PAGES.map((page, i) => (
          <li key={page.href}>
            <a href={page.href}>
              <span className="stat">2.{i + 1}</span> {page.title}
            </a>
            <p>{page.text}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
