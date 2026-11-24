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
          </div>
        ))}
      </div>
      <p className="aide">Les étapes d'une séquence sont enchaînées sans arrêt ; seul « attends » immobilise le bras.</p>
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
          <div className="progres-texte"><span>{p.nom}{p.pause ? " — en pause" : ""}</span><span>{fmt(p.t)} / {fmt(p.duree)} s</span></div>
          <div className="jauge"><i style={{ width: `${(p.t / p.duree) * 100}%` }} /></div>
        </> : <div className="progres-texte muet"><span>{bouge ? "Mouvement manuel" : "Aucun trajet en cours"}</span>
          <span>écart max {fmt(Math.max(...e.ecart.map(Math.abs)), 2)}°</span></div>}
      </div>
      <button disabled={!p} onClick={() => signal("pause", { valeur: !p?.pause })}>{p?.pause ? "Reprendre" : "Pause"}</button>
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
  const [onglet, setOnglet] = useState<"articulations" | "outil" | "poses">(
    depart === "outil" || depart === "poses" ? depart : "articulations");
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
        </div>
        {!actif && <p className="aide bandeau">{e.etat === "deconnecte" ? "Connectez-vous pour commander le bras." : "Cliquez sur « Activer » pour commander le bras."}</p>}
        {onglet === "articulations" && <Articulations e={e} modele={modele} actif={actif} />}
        {onglet === "outil" && <Outil e={e} modele={modele} actif={actif} />}
        {onglet === "poses" && <Poses e={e} modele={modele} actif={actif} />}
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
