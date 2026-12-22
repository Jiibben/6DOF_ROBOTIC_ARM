// Liaison avec le serveur Python : description du bras, etat pousse 25 fois
// par seconde, ordres. L'etat rapide vit dans un objet modifie sur place
// (lu par la scene 3D a chaque image) ; React n'est prevenu que 8 fois par
// seconde, pour les panneaux.
import { useEffect, useState } from "react";

export type Forme = {
  forme: "cylindre" | "boite" | "maillage";
  rayon?: number; hauteur?: number; axe?: "x" | "y" | "z";
  taille?: number[]; arrondi?: number; pos?: number[]; couleur?: string;
  maillage?: string; rot?: number[]; echelle?: number;
};
export type Articulation = {
  nom: string; origine: number[]; axe: "y" | "z" | null;
  signe?: number; min?: number; max?: number; vitesse?: number;
};
export type Modele = {
  articulations: Articulation[]; segments: Forme[][];
  poses: Record<string, number[]>; sequences: string[];
  longueurs: { epaule: number; bras: number; avant_bras: number; main: number };
  sol?: number;   // hauteur du sol de la vue (mm) : la table, sous la base
  pose_travail: number[]; vitesse_outil: number; vitesse_outil_max: number; hauteur_mini: number;
};
export type Message = { n: number; niveau: "info" | "ok" | "avert" | "erreur"; texte: string; heure: string };
export type Etat = {
  liaison: "simulation" | "reel" | null;
  etat: "deconnecte" | "connexion" | "repos" | "activation" | "actif";
  mouvement: "tenue" | "poursuite" | "jog" | "trajectoire";
  q: number[]; ref: number[]; cible: number[];
  outil: { pos: number[]; angles: number[]; direction: number[] };
  outil_mes: number[];
  but: number[] | null;               // point vise par l'outil (mm), s'il y en a un
  progres: { t: number; duree: number; nom: string; pause: boolean; boucle?: boolean; tours?: number } | null;
  allure: number; singulier: boolean; ecart: number[]; limites: number[][];
  cartes: { nom: string; tampon: number | null; cycle: number | null }[];
};
export type Trajet = { duree: number; trace: number[][]; fin: number[] };

const vide: Etat = {
  liaison: null, etat: "deconnecte", mouvement: "tenue",
  q: [0, 0, 0, 0, 0, 0], ref: [0, 0, 0, 0, 0, 0], cible: [0, 0, 0, 0, 0, 0],
  outil: { pos: [0, 0, 0], angles: [0, 0, 0], direction: [0, 0, 1] }, outil_mes: [0, 0, 0],
  but: null, progres: null, allure: 0.5, singulier: false, ecart: [0, 0, 0, 0, 0, 0], cartes: [],
  limites: [[-180, 180], [-180, 180], [-180, 180], [-180, 180], [-180, 180], [-180, 180]],
};

// Etat partage, lu directement par la scene 3D.
export const direct = {
  etat: vide,
  relie: false,                       // WebSocket ouvert
  messages: [] as Message[],
  apercu: null as Trajet | null,      // apercu demande par ce navigateur (fantome + chemin)
  prevu: null as number[][] | null,   // chemin du trajet en cours ou du dernier execute (mm)
  trace: [] as number[][],            // chemin parcouru par l'outil (mm)
  // Outil tenu a la souris dans la vue 3D : point vise (mm) et, s'il est
  // refuse par le serveur, la raison.
  glisse: null as { pos: number[]; refus: string | null } | null,
  version: 0,
};

const abonnes = new Set<() => void>();
const prevenir = () => { direct.version++; abonnes.forEach((f) => f()); };

let socket: WebSocket | null = null;
let numero = 0;
const attentes = new Map<number, (r: any) => void>();

function noter(niveau: Message["niveau"], texte: string) {
  const heure = new Date().toLocaleTimeString("fr-FR");
  direct.messages = [...direct.messages, { n: -Date.now(), niveau, texte, heure }].slice(-200);
  prevenir();
}

function ouvrir() {
  const adresse = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`;
  socket = new WebSocket(adresse);
  socket.onopen = () => { direct.relie = true; prevenir(); };
  socket.onclose = () => {
    direct.relie = false;
    direct.etat = { ...direct.etat, etat: "deconnecte", liaison: null };
    attentes.forEach((f) => f({ ok: false, erreur: "serveur injoignable" }));
    attentes.clear();
    prevenir();
    setTimeout(ouvrir, 1000);
  };
  socket.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.etat) {
      const { messages, ...etat } = m.etat;
      direct.etat = etat;
      if (messages.length) direct.messages = [...direct.messages, ...messages].slice(-200);
      if (m.trace) direct.trace = (m.trace.neuve ? [] : direct.trace).concat(m.trace.points).slice(-6000);
      if (m.prevu !== undefined) direct.prevu = m.prevu;
    } else if (m.rep !== undefined) {
      attentes.get(m.rep)?.(m);
      attentes.delete(m.rep);
    }
  };
}
ouvrir();
setInterval(prevenir, 125);

// Envoie un ordre et attend la reponse. Un refus est affiche dans les messages.
export function ordre(cmd: string, params: Record<string, any> = {}, silencieux = false): Promise<any> {
  return new Promise((resoudre) => {
    if (!socket || socket.readyState !== WebSocket.OPEN) return resoudre({ ok: false, erreur: "serveur injoignable" });
    const id = ++numero;
    attentes.set(id, (r) => {
      if (!r.ok && !silencieux) noter("erreur", r.erreur);
      resoudre(r);
    });
    socket.send(JSON.stringify({ cmd, id, ...params }));
  });
}

// Ordre repete tant qu'un bouton est tenu : pas de reponse attendue.
export function signal(cmd: string, params: Record<string, any> = {}) {
  if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ cmd, ...params }));
}

export function effacerTrace() { direct.apercu = null; signal("effacer_trace"); prevenir(); }
export function montrerApercu(t: Trajet | null) { direct.apercu = t; prevenir(); }

// Rafraichit le composant a chaque changement (8 fois par seconde).
export function useDirect() {
  const [, set] = useState(0);
  useEffect(() => {
    const f = () => set((n) => n + 1);
    abonnes.add(f);
    return () => { abonnes.delete(f); };
  }, []);
  return direct;
}

export async function chargerModele(): Promise<Modele> {
  for (;;) {
    try {
      const r = await fetch("/api/modele");
      if (r.ok) return await r.json();
    } catch { /* serveur pas encore la */ }
    await new Promise((f) => setTimeout(f, 1000));
  }
}
