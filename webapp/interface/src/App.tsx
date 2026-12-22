import { useEffect, useRef, useState } from "react";
import Scene from "./Scene";
import { chargerModele, direct, effacerTrace, Etat, Modele, montrerApercu, ordre, signal, useDirect } from "./liaison";

const AXES = ["J1", "J2", "J3", "J4", "J5", "J6"];
const fmt = (v: number, n = 1) => (Object.is(Number(v.toFixed(n)), -0) ? 0 : v).toFixed(n);

// Bouton a maintenir : l'ordre est rappele 10 fois par seconde tant qu'il
// est tenu, et "relacher" est envoye des qu'on le lache (ou qu'on sort).
function Maintenir({ debut, fin, actif, children, classe = "" }:
  { debut: () => void; fin: () => void; actif: boolean; children: any; classe?: string }) {
  const minuterie = useRef<number | null>(null);
  const lacher = () => {
    if (minuterie.current === null) return;
    clearInterval(minuterie.current);
    minuterie.current = null;
    fin();
  };
  useEffect(() => lacher, []);
  return (
    <button className={`jog ${classe}`} disabled={!actif}
      onPointerDown={(e) => {
        if (!actif) return;
        (e.target as HTMLElement).setPointerCapture(e.pointerId);
        debut();
        minuterie.current = window.setInterval(debut, 100);
      }}
      onPointerUp={lacher} onPointerCancel={lacher} onLostPointerCapture={lacher} onContextMenu={(e) => e.preventDefault()}>
      {children}
    </button>
  );
}

function Statut({ e, relie }: { e: Etat; relie: boolean }) {
  const texte = !relie ? "Serveur injoignable" : {
    deconnecte: "Déconnecté", connexion: "Connexion…", repos: "Au repos — bras tenu",
    activation: "Activation…", actif: e.mouvement === "tenue" ? "Actif — immobile" : "Actif — en mouvement",
  }[e.etat];
  const ton = !relie ? "rouge" : e.etat === "actif" ? (e.mouvement === "tenue" ? "vert" : "orange") : e.etat === "repos" ? "bleu" : "gris";
  return <span className={`pastille ${ton}`}><i />{texte}</span>;
}

function Entete({ e, relie }: { e: Etat; relie: boolean }) {
  const immobile = e.mouvement === "tenue";
  return (
    <div className="carte entete">
      <div className="titre">
        <h1>Bras 6DOF</h1>
        {e.liaison && <span className={`mode ${e.liaison}`}>{e.liaison === "simulation" ? "SIMULATION" : "BRAS RÉEL"}</span>}
      </div>
      <Statut e={e} relie={relie} />
      <div className="rangee">
        {e.etat === "deconnecte" && <>
          <button className="principal" onClick={() => ordre("connecter", { mode: "simulation" })}>Simulation</button>
          <button onClick={() => {
            if (confirm("Connexion au bras réel.\n\nÊtes-vous à côté du bras, arrêt d'urgence à portée de main ?"))
              ordre("connecter", { mode: "reel" });
          }}>Bras réel</button>
        </>}
        {e.etat === "repos" && <>
          <button className="principal" onClick={() => ordre("activer")}>Activer</button>
          <button onClick={() => ordre("diagnostic")}>Diagnostic</button>
          <button onClick={() => ordre("deconnecter")}>Déconnecter</button>
        </>}
        {e.etat === "actif" && <>
          <button disabled={!immobile} onClick={() => ordre("desactiver")}>Désactiver</button>
          <button disabled={!immobile} onClick={() => ordre("deconnecter")}>Déconnecter</button>
        </>}
      </div>
      {e.etat === "actif" && e.cartes.some((c) => c.cycle !== null) && <p className="aide" title="Durée maximale d'un cycle de suivi sur la carte (20 ms prévus) et avance du tampon de consignes (120 ms prévus)">
        {e.cartes.map((c) => `${c.nom} : cycle ${c.cycle ?? "?"} ms, tampon ${c.tampon ?? "?"} ms`).join(" · ")}</p>}
      {e.etat === "repos" && <p className="aide">« Activer » lance l'envoi continu des consignes. Rien ne bouge tant que vous ne donnez pas d'ordre.</p>}
    </div>
  );
}

function Articulations({ e, modele, actif }: { e: Etat; modele: Modele; actif: boolean }) {
  // Valeur d'un curseur pendant qu'on le tient ; sinon il suit la consigne.
  const [tenu, setTenu] = useState<{ axe: number; valeur: number } | null>(null);
  const dernier = useRef(0);
  const viser = (axe: number, valeur: number, force = false) => {
    const t = performance.now();
    if (!force && t - dernier.current < 70) return;
    dernier.current = t;
    signal("cible", { q: AXES.map((_, i) => (i === axe ? valeur : null)) });
  };
  const libre = actif && (e.mouvement === "tenue" || e.mouvement === "poursuite");
  return (
    <div className="bloc">
      {AXES.map((nom, i) => {
        const [lo, hi] = e.limites[i];
        const valeur = tenu?.axe === i ? tenu.valeur : e.cible[i];
        const pres = Math.min(e.q[i] - lo, hi - e.q[i]) < 3;
        return (
          <div className="axe" key={nom}>
            <div className="axe-tete">
              <b>{nom}</b>
              <span className={`valeur ${pres ? "alerte" : ""}`}>{fmt(e.q[i])}°</span>
              <span className="bornes">{fmt(lo, 0)} … {fmt(hi, 0)}</span>
            </div>
            <div className="axe-commande">
              <Maintenir actif={libre} debut={() => signal("jog_art", { axe: i, sens: -1 })} fin={() => signal("jog_art", { axe: i, sens: 0 })}>−</Maintenir>
              <input type="range" min={lo} max={hi} step={0.1} value={valeur} disabled={!libre}
                style={{ "--mes": Math.min(1, Math.max(0, (e.q[i] - lo) / (hi - lo))) } as any}
                onChange={(ev) => { const v = Number(ev.target.value); setTenu({ axe: i, valeur: v }); viser(i, v); }}
                onPointerUp={() => { if (tenu) viser(tenu.axe, tenu.valeur, true); setTenu(null); }}
                onKeyUp={() => { if (tenu) viser(tenu.axe, tenu.valeur, true); setTenu(null); }} />
              <Maintenir actif={libre} debut={() => signal("jog_art", { axe: i, sens: 1 })} fin={() => signal("jog_art", { axe: i, sens: 0 })}>+</Maintenir>
            </div>
          </div>
        );
      })}
      <div className="rangee">
        <button disabled={!actif || e.mouvement !== "tenue"} onClick={() => ordre("aller", { type: "J", q: modele.pose_travail, nom: "pose de travail" })}>Pose de travail</button>
        <button disabled={!actif || e.mouvement !== "tenue"} onClick={() => ordre("aller", { type: "J", q: [0, 0, 0, 0, 0, 0], nom: "pose droite" })}>Droit (zéro)</button>
      </div>
    </div>
  );
}

const JOG_CART: [string, number, string][] = [["X", 0, "mm"], ["Y", 1, "mm"], ["Z", 2, "mm"], ["RX", 3, "°"], ["RY", 4, "°"], ["RZ", 5, "°"]];

function Outil({ e, modele, actif }: { e: Etat; modele: Modele; actif: boolean }) {
  const [repere, setRepere] = useState<"monde" | "outil">("monde");
  const [cible, setCible] = useState<string[] | null>(null);
  const [genre, setGenre] = useState<"L" | "J">("L");
  const [vitesse, setVitesse] = useState(modele.vitesse_outil);
  const pos = e.outil.pos;
  const saisie = cible ?? pos.map((v) => fmt(v, 0));
  const libreJog = actif && (e.mouvement === "tenue" || e.mouvement === "jog");
  const immobile = actif && e.mouvement === "tenue";
  const vecteur = (k: number, s: number) => JOG_CART.map((_, i) => (i === k ? s : 0));
  const aller = async (apercu: boolean, points?: number[][], nom?: string) => {
    const params = points
      ? { points: points.map((p) => ({ type: "L", pos: p, vitesse })), nom }
      : { type: genre, pos: saisie.map(Number), vitesse };
    const r = await ordre(points ? "trajet" : "aller", { ...params, apercu });
    if (r.ok) montrerApercu(apercu ? r : null);
  };
  const [x, y, z] = pos;
  // Vers le bras (x - c), pas vers l'exterieur : depuis la pose de travail, 80 mm plus loin
  // demanderait a J5 de depasser sa limite.
  const carre = (c: number) => [[x, y + c / 2, z], [x - c, y + c / 2, z], [x - c, y - c / 2, z], [x, y - c / 2, z], [x, y, z]];
  return (
    <div className="bloc">
      <div className="coordonnees">
        {["X", "Y", "Z"].map((n, i) => <div key={n}><small>{n}</small><b>{fmt(pos[i])}</b><small>mm</small></div>)}
      </div>
      <p className="aide">Direction de l'outil : {e.outil.direction.map((v) => fmt(v, 2)).join("  ")}
        {e.singulier && <span className="alerte"> — proche d'une singularité</span>}</p>

      <div className="sous-titre">Jog cartésien
        <span className="bascule">
          <button className={repere === "monde" ? "choisi" : ""} onClick={() => setRepere("monde")}>Monde</button>
          <button className={repere === "outil" ? "choisi" : ""} onClick={() => setRepere("outil")}>Outil</button>
        </span>
      </div>
      <div className="grille-jog">
        {JOG_CART.map(([nom, k]) => (
          <div key={nom} className="paire">
            <Maintenir actif={libreJog} debut={() => signal("jog_cart", { v: vecteur(k, -1), repere })} fin={() => signal("jog_cart", { v: vecteur(k, 0), repere })}>−</Maintenir>
            <span>{nom}</span>
            <Maintenir actif={libreJog} debut={() => signal("jog_cart", { v: vecteur(k, 1), repere })} fin={() => signal("jog_cart", { v: vecteur(k, 0), repere })}>+</Maintenir>
          </div>
        ))}
      </div>

      <div className="sous-titre">Aller à un point</div>
      <div className="champs">
        {["X", "Y", "Z"].map((n, i) => (
          <label key={n}>{n}
            <input type="number" value={saisie[i]} step={5}
              onChange={(ev) => setCible(saisie.map((v, k) => (k === i ? ev.target.value : v)))} />
          </label>
        ))}
      </div>
      <div className="rangee">
        <span className="bascule">
          <button className={genre === "L" ? "choisi" : ""} onClick={() => setGenre("L")}>Ligne droite</button>
          <button className={genre === "J" ? "choisi" : ""} onClick={() => setGenre("J")}>Articulaire</button>
        </span>
        <label className="compact">{vitesse} mm/s
          <input type="range" min={5} max={modele.vitesse_outil_max} step={5} value={vitesse} onChange={(ev) => setVitesse(Number(ev.target.value))} />
        </label>
      </div>
      <div className="rangee">
        <button disabled={!immobile} onClick={() => aller(true)}>Aperçu</button>
        <button className="principal" disabled={!immobile} onClick={() => aller(false).then(() => setCible(null))}>Exécuter</button>
        <button disabled={!cible} onClick={() => setCible(null)}>Position actuelle</button>
      </div>

      <div className="sous-titre">Figures (lignes droites enchaînées)</div>
      <div className="rangee">
        <button disabled={!immobile} onClick={() => aller(false, carre(80), "carré 80 mm")}>Carré 80 mm</button>
        <button disabled={!immobile} onClick={() => aller(false, [[x, y + 100, z], [x, y - 100, z], [x, y, z]], "aller-retour")}>Aller-retour 200 mm</button>
        <button disabled={!immobile} onClick={() => aller(false, [[x, y, z + 60], [x, y, z]], "montée-descente")}>Montée 60 mm</button>
      </div>
    </div>
  );
}

function Poses({ e, modele, actif }: { e: Etat; modele: Modele; actif: boolean }) {
  const [poses, setPoses] = useState(modele.poses);
  const [nom, setNom] = useState("");
  const immobile = actif && e.mouvement === "tenue";
  const lancer = async (cmd: string, params: any) => { const r = await ordre(cmd, params); if (r.ok) montrerApercu(params.apercu ? r : null); };
  return (
    <div className="bloc">
      <div className="sous-titre">Poses enregistrées</div>
      <div className="liste">
        {Object.entries(poses).map(([n, q]) => (
          <div className="ligne" key={n}>
            <div><b>{n}</b><small>{q.map((v) => fmt(v, 0)).join("  ")}</small></div>
            <button disabled={!immobile} onClick={() => lancer("pose_aller", { nom: n })}>Aller</button>
            <button className="discret" title="Supprimer" onClick={async () => {
              if (!confirm(`Supprimer la pose « ${n} » ?`)) return;
              const r = await ordre("pose_supprimer", { nom: n }); if (r.ok) setPoses(r.poses);
            }}>✕</button>
          </div>
        ))}
      </div>
      <div className="rangee">
        <input type="text" placeholder="nom_de_la_pose" value={nom} onChange={(ev) => setNom(ev.target.value)} />
        <button disabled={!nom || e.etat === "deconnecte"} onClick={async () => {
          const r = await ordre("pose_enregistrer", { nom }); if (r.ok) { setPoses(r.poses); setNom(""); }
        }}>Enregistrer la pose actuelle</button>
      </div>

      <div className="sous-titre">Séquences</div>
      <div className="liste">
        {modele.sequences.map((n) => (
          <div className="ligne" key={n}>
            <div><b>{n}</b><small>sequences/{n}.seq</small></div>
            <button disabled={!immobile} onClick={() => lancer("sequence", { nom: n, apercu: true })}>Aperçu</button>
            <button className="principal" disabled={!immobile} onClick={() => lancer("sequence", { nom: n })}>Jouer</button>
            <button disabled={!immobile} title="Rejouer sans fin ; « Finir le tour » ou « Arrêt doux » pour terminer"
              onClick={() => lancer("sequence", { nom: n, boucle: true })}>Boucle</button>
          </div>
        ))}
      </div>
      <p className="aide">Les étapes d'une séquence sont enchaînées sans arrêt ; seul « attends » immobilise le bras. « Boucle » la rejoue jusqu'à « Finir le tour » (s'arrête à la fin du tour) ou « Arrêt doux » ; la séquence doit revenir à son point de départ.</p>
    </div>
  );
}

// ------------------------------------------------------------ onglet Dessin

type Point = [number, number];
const TOILE = 320;   // cote de la zone de dessin, en pixels

// Lit un SVG dans le navigateur : chaque forme (chemin, cercle, rectangle,
// ligne, polyligne, polygone, ellipse) est echantillonnee le long de sa
// longueur, transformations comprises ; un saut dans un chemin commence un
// nouveau trait.
function traitsDepuisSvg(texte: string): Point[][] {
  const doc = new DOMParser().parseFromString(texte, "image/svg+xml");
  const svg = doc.querySelector("svg");
  if (!svg) throw new Error("fichier SVG illisible");
  const hote = document.createElement("div");
  hote.style.cssText = "position:absolute;left:-10000px;top:0;width:1px;height:1px;overflow:hidden";
  hote.appendChild(document.importNode(svg, true));
  document.body.appendChild(hote);
  try {
    const racine = hote.querySelector("svg") as SVGSVGElement;
    const formes = Array.from(racine.querySelectorAll("path, circle, ellipse, rect, line, polyline, polygon")) as SVGGeometryElement[];
    const longueurs = formes.map((f) => { try { return f.getTotalLength(); } catch { return 0; } });
    const pas = Math.max(...longueurs, 1) / 600;
    const traits: Point[][] = [];
    formes.forEach((f, k) => {
      const L = longueurs[k];
      if (!(L > 0)) return;
      const m = f.getCTM();
      let trait: Point[] = [];
      let avant: Point | null = null;
      const n = Math.max(2, Math.ceil(L / pas));
      for (let i = 0; i <= n; i++) {
        let p = f.getPointAtLength((L * i) / n);
        if (m) p = p.matrixTransform(m);
        const q: Point = [p.x, p.y];
        if (avant && Math.hypot(q[0] - avant[0], q[1] - avant[1]) > 4 * pas) {
          if (trait.length > 1) traits.push(trait);
          trait = [];
        }
        trait.push(q);
        avant = q;
      }
      if (trait.length > 1) traits.push(trait);
    });
    return traits;
  } finally {
    hote.remove();
  }
}

// Ramene des traits dans la zone de dessin (marge de 10 %), pour l'affichage.
function cadrer(traits: Point[][]): Point[][] {
  const xs = traits.flat().map((p) => p[0]), ys = traits.flat().map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const e = (TOILE * 0.8) / Math.max(x1 - x0, y1 - y0, 1e-9);
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  return traits.map((t) => t.map(([x, y]) => [TOILE / 2 + (x - cx) * e, TOILE / 2 + (y - cy) * e] as Point));
}

function exporterSvg(traits: Point[][]) {
  const corps = traits.map((t) => `  <polyline fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${t.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")}"/>`).join("\n");
  const texte = `<svg xmlns="http://www.w3.org/2000/svg" width="${TOILE}" height="${TOILE}" viewBox="0 0 ${TOILE} ${TOILE}">\n${corps}\n</svg>\n`;
  const lien = document.createElement("a");
  lien.href = URL.createObjectURL(new Blob([texte], { type: "image/svg+xml" }));
  lien.download = `dessin_${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}.svg`;
  lien.click();
  URL.revokeObjectURL(lien.href);
}

function Dessin({ e, actif }: { e: Etat; actif: boolean }) {
  const [traits, setTraits] = useState<Point[][]>([]);
  const [plan, setPlan] = useState<"vertical" | "table">("vertical");
  const [taille, setTaille] = useState(150);
  const [vitesse, setVitesse] = useState(40);
  const [recul, setRecul] = useState(20);
  const [miroir, setMiroir] = useState(false);
  const [nom, setNom] = useState("");
  const toile = useRef<HTMLCanvasElement>(null);
  const enCours = useRef<Point[] | null>(null);
  const fichier = useRef<HTMLInputElement>(null);
  const immobile = actif && e.mouvement === "tenue";

  const dessiner = (liste: Point[][]) => {
    const c = toile.current;
    if (!c) return;
    const g = c.getContext("2d")!;
    g.clearRect(0, 0, TOILE, TOILE);
    g.strokeStyle = "rgba(255,255,255,0.06)";
    for (let k = 40; k < TOILE; k += 40) { g.beginPath(); g.moveTo(k, 0); g.lineTo(k, TOILE); g.moveTo(0, k); g.lineTo(TOILE, k); g.stroke(); }
    g.strokeStyle = "#ff7a1a"; g.lineWidth = 2.5; g.lineCap = "round"; g.lineJoin = "round";
    for (const t of liste) {
      g.beginPath();
      t.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
      g.stroke();
    }
    if (liste.length) { const [x, y] = liste[0][0]; g.fillStyle = "#4cc9f0"; g.beginPath(); g.arc(x, y, 4, 0, 7); g.fill(); }
  };
  useEffect(() => dessiner(traits), [traits]);

  const point = (ev: React.PointerEvent): Point => {
    const r = toile.current!.getBoundingClientRect();
    return [((ev.clientX - r.left) / r.width) * TOILE, ((ev.clientY - r.top) / r.height) * TOILE];
  };
  const envoyer = async (params: Record<string, any>) => {
    const r = await ordre("dessin", { traits, plan, taille, vitesse, recul, miroir, ...params });
    if (r.ok && !params.enregistrer) montrerApercu(params.apercu ? r : null);
    return r;
  };

  return (
    <div className="bloc">
      <div className="sous-titre">Dessin <small className="aide">tracé en l'air, comme le cœur</small></div>
      <canvas ref={toile} width={TOILE} height={TOILE} className="toile"
        onPointerDown={(ev) => { (ev.target as HTMLElement).setPointerCapture(ev.pointerId); enCours.current = [point(ev)]; }}
        onPointerMove={(ev) => {
          const t = enCours.current;
          if (!t) return;
          const p = point(ev), d = t[t.length - 1];
          if (Math.hypot(p[0] - d[0], p[1] - d[1]) < 1.5) return;
          t.push(p);
          dessiner([...traits, t]);
        }}
        onPointerUp={() => { const t = enCours.current; enCours.current = null; if (t && t.length > 1) setTraits([...traits, t]); }}
        onPointerCancel={() => { enCours.current = null; dessiner(traits); }} />
      <div className="rangee">
        <button disabled={!traits.length} onClick={() => setTraits(traits.slice(0, -1))}>Annuler</button>
        <button disabled={!traits.length} onClick={() => { setTraits([]); montrerApercu(null); }}>Effacer</button>
        <button onClick={() => fichier.current?.click()}>Importer un SVG</button>
        <button disabled={!traits.length} onClick={() => exporterSvg(traits)}>Exporter en SVG</button>
        <input ref={fichier} type="file" accept=".svg,image/svg+xml" hidden onChange={async (ev) => {
          const f = ev.target.files?.[0];
          ev.target.value = "";
          if (!f) return;
          try {
            const lus = traitsDepuisSvg(await f.text());
            if (!lus.length) throw new Error("aucun trait trouvé dans le fichier");
            setTraits(cadrer(lus));
          } catch (err: any) { alert(`SVG : ${err.message ?? err}`); }
        }} />
      </div>
      <p className="aide">{traits.length} trait(s), {traits.reduce((s, t) => s + t.length, 0)} points. Le point bleu marque le départ.</p>

      <div className="sous-titre">Réglages</div>
      <div className="rangee">
        <span className="bascule">
          <button className={plan === "vertical" ? "choisi" : ""} onClick={() => setPlan("vertical")}>Plan vertical</button>
          <button className={plan === "table" ? "choisi" : ""} onClick={() => setPlan("table")}>Au-dessus de la table</button>
        </span>
        <button className={miroir ? "choisi" : ""} onClick={() => setMiroir(!miroir)}
          title="Retourne le dessin gauche-droite, pour qu'il se lise à l'endroit du côté du bras">Miroir</button>
      </div>
      <label className="reglage">Taille {taille} mm
        <input type="range" min={40} max={250} step={10} value={taille} onChange={(ev) => setTaille(Number(ev.target.value))} /></label>
      <label className="reglage">Vitesse {vitesse} mm/s
        <input type="range" min={10} max={80} step={5} value={vitesse} onChange={(ev) => setVitesse(Number(ev.target.value))} /></label>
      <label className="reglage">Recul entre deux traits {recul} mm
        <input type="range" min={0} max={40} step={5} value={recul} onChange={(ev) => setRecul(Number(ev.target.value))} /></label>
      <p className="aide">{plan === "vertical"
        ? (miroir ? "Plan vertical à 360 mm devant le bras, outil horizontal ; miroir : se lit du côté du bras (tableau)."
                  : "Plan vertical à 360 mm devant le bras, outil horizontal ; se lit de face.")
        : "Plan à 150 mm au-dessus de la base, outil vers le bas ; se lit depuis derrière le bras."}</p>

      <div className="rangee">
        <button disabled={!traits.length || e.etat === "deconnecte"} onClick={() => envoyer({ apercu: true })}>Aperçu</button>
        <button className="principal" disabled={!traits.length || !immobile} onClick={() => envoyer({})}>Tracer</button>
      </div>
      <div className="rangee">
        <input type="text" placeholder="nom_de_la_sequence" value={nom} onChange={(ev) => setNom(ev.target.value)} />
        <button disabled={!traits.length || !nom} onClick={async () => { const r = await envoyer({ enregistrer: nom }); if (r.ok) setNom(""); }}>Enregistrer en séquence</button>
      </div>
      <p className="aide">« Aperçu » montre le trajet de l'outil dans la vue 3D sans bouger. Le dessin est vérifié par le planificateur (portée, limites, singularités) avant tout mouvement. Modèle non vérifié sur le bras : simulation d'abord, puis faible allure.</p>
    </div>
  );
}

function Barre({ e }: { e: Etat }) {
  const p = e.progres;
  const bouge = e.mouvement !== "tenue";
  return (
    <div className="carte barre">
      <label className="allure">Allure <b>{Math.round(e.allure * 100)} %</b>
        <input type="range" min={5} max={100} step={5} value={Math.round(e.allure * 100)}
          onChange={(ev) => signal("allure", { valeur: Number(ev.target.value) / 100 })} />
      </label>
      <div className="progres">
        {p ? <>
          <div className="progres-texte"><span>{p.nom}{p.tours && (p.boucle || p.tours > 1) ? ` — tour ${p.tours}${p.boucle ? "" : " (dernier)"}` : ""}{p.pause ? " — en pause" : ""}</span><span>{fmt(p.t)} / {fmt(p.duree)} s</span></div>
          <div className="jauge"><i style={{ width: `${(p.t / p.duree) * 100}%` }} /></div>
        </> : <div className="progres-texte muet"><span>{bouge ? "Mouvement manuel" : "Aucun trajet en cours"}</span>
          <span>écart max {fmt(Math.max(...e.ecart.map(Math.abs)), 2)}°</span></div>}
      </div>
      <button disabled={!p} onClick={() => signal("pause", { valeur: !p?.pause })}>{p?.pause ? "Reprendre" : "Pause"}</button>
      {p?.boucle && <button onClick={() => signal("finir_boucle")} title="La boucle s'arrête à la fin du tour en cours">Finir le tour</button>}
      <button disabled={!bouge} onClick={() => signal("arreter")}>Arrêt doux</button>
      <button onClick={() => effacerTrace()}>Effacer la trace</button>
      <button className="stop" disabled={e.etat !== "actif"} onClick={() => signal("arret_immediat")} title="Échap">STOP</button>
    </div>
  );
}

function Messages() {
  const d = useDirect();
  const [ouvert, setOuvert] = useState(false);
  const liste = ouvert ? d.messages.slice(-60) : d.messages.slice(-3);
  const fin = useRef<HTMLDivElement>(null);
  useEffect(() => { fin.current?.scrollIntoView({ block: "end" }); }, [d.messages.length, ouvert]);
  return (
    <div className={`carte messages ${ouvert ? "ouvert" : ""}`} onClick={() => setOuvert(!ouvert)} title="Cliquer pour tout voir">
      {liste.length === 0 && <div className="message info"><span>—</span>Aucun message.</div>}
      {liste.map((m) => <div key={m.n} className={`message ${m.niveau}`}><span>{m.heure}</span>{m.texte}</div>)}
      <div ref={fin} />
    </div>
  );
}

export default function App() {
  const [modele, setModele] = useState<Modele | null>(null);
  // L'onglet de depart peut etre donne dans l'adresse : /#outil, /#poses.
  const depart = location.hash.slice(1);
  const [onglet, setOnglet] = useState<"articulations" | "outil" | "poses" | "dessin">(
    depart === "outil" || depart === "poses" || depart === "dessin" ? depart : "articulations");
  const d = useDirect();
  const e = d.etat;
  useEffect(() => { chargerModele().then(setModele); }, []);
  useEffect(() => {
    const touche = (ev: KeyboardEvent) => { if (ev.key === "Escape") signal("arret_immediat"); };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, []);
  if (!modele) return <div className="attente">Connexion au serveur…</div>;
  const actif = e.etat === "actif";
  return (
    <div className="page">
      <div className="scene"><Scene modele={modele} /></div>
      <div className="gauche">
        <Entete e={e} relie={d.relie} />
        <Messages />
      </div>
      <div className="carte droite">
        <div className="onglets">
          <button className={onglet === "articulations" ? "choisi" : ""} onClick={() => setOnglet("articulations")}>Articulations</button>
          <button className={onglet === "outil" ? "choisi" : ""} onClick={() => setOnglet("outil")}>Outil</button>
          <button className={onglet === "poses" ? "choisi" : ""} onClick={() => setOnglet("poses")}>Séquences</button>
          <button className={onglet === "dessin" ? "choisi" : ""} onClick={() => setOnglet("dessin")}>Dessin</button>
        </div>
        {!actif && <p className="aide bandeau">{e.etat === "deconnecte" ? "Connectez-vous pour commander le bras." : "Cliquez sur « Activer » pour commander le bras."}</p>}
        {onglet === "articulations" && <Articulations e={e} modele={modele} actif={actif} />}
        {onglet === "outil" && <Outil e={e} modele={modele} actif={actif} />}
        {onglet === "poses" && <Poses e={e} modele={modele} actif={actif} />}
        {onglet === "dessin" && <Dessin e={e} actif={actif} />}
      </div>
      <Barre e={e} />
      <div className="legende">
        <span><i className="reel" />position mesurée</span><span><i className="cible" />cible</span>
        <span><i className="trace" />trace de l'outil</span>
        {actif && (d.glisse?.refus
          ? <span className="alerte">{d.glisse.refus}</span>
          : <span><i className="poignee" />boule orange : glisser pour déplacer l'outil (Maj : vertical)</span>)}
      </div>
    </div>
  );
}

// Pour les essais dans la console du navigateur.
(window as any).bras = { direct, ordre };
