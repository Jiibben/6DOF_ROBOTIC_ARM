// Vue 3D : le bras (position mesuree), le fantome de la cible, la trace de
// l'outil et l'apercu du trajet planifie. La boule au bout du bras s'attrape
// a la souris pour deplacer l'outil.
// Le serveur travaille en millimetres, Z vers le haut. Ici tout le contenu
// "bras" est dans un groupe tourne et mis a l'echelle : three.js garde son
// Y vers le haut et ses metres.
import { RefObject, useEffect, useMemo, useRef } from "react";
import { Canvas, ThreeEvent, useFrame, useLoader, useThree } from "@react-three/fiber";
import { ContactShadows, Environment, Grid, Lightformer, Line, OrbitControls, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";
import { direct, Forme, Modele, ordre, useDirect } from "./liaison";

const COULEURS: Record<string, { color: string; metalness: number; roughness: number }> = {
  corps: { color: "#e8eaee", metalness: 0.05, roughness: 0.42 },
  sombre: { color: "#20242c", metalness: 0.35, roughness: 0.5 },
  accent: { color: "#ff7a1a", metalness: 0.1, roughness: 0.35 },
  metal: { color: "#c3c8d0", metalness: 0.95, roughness: 0.22 },
};

// Cylindre a aretes adoucies, d'axe Y.
function geometrieCylindre(rayon: number, hauteur: number) {
  const c = Math.min(2.5, hauteur / 4, rayon / 4), h = hauteur / 2;
  const profil = [[0, -h], [rayon - c, -h], [rayon, -h + c], [rayon, h - c], [rayon - c, h], [0, h]];
  return new THREE.LatheGeometry(profil.map(([x, y]) => new THREE.Vector2(x, y)), 56);
}

function Maillage({ f, materiau }: { f: Forme; materiau: THREE.Material }) {
  const geo = useLoader(STLLoader, `/maillages/${f.maillage}`);
  const rot = (f.rot ?? [0, 0, 0]).map((a) => (a * Math.PI) / 180) as [number, number, number];
  return <mesh geometry={geo} material={materiau} position={(f.pos ?? [0, 0, 0]) as any} rotation={rot}
    scale={f.echelle ?? 1} castShadow receiveShadow />;
}

function Piece({ f, fantome }: { f: Forme; fantome?: THREE.Material }) {
  const materiau = useMemo(
    () => fantome ?? new THREE.MeshStandardMaterial({ ...(COULEURS[f.couleur ?? "corps"] ?? COULEURS.corps), envMapIntensity: 0.9 }),
    [f.couleur, fantome]);
  const geo = useMemo(() => (f.forme === "cylindre" ? geometrieCylindre(f.rayon!, f.hauteur!) : null), [f]);
  const pos = (f.pos ?? [0, 0, 0]) as [number, number, number];
  if (f.forme === "maillage") return <Maillage f={f} materiau={materiau} />;
  if (f.forme === "cylindre") {
    const rot: [number, number, number] = f.axe === "z" ? [Math.PI / 2, 0, 0] : f.axe === "x" ? [0, 0, Math.PI / 2] : [0, 0, 0];
    return <mesh geometry={geo!} material={materiau} position={pos} rotation={rot} castShadow={!fantome} receiveShadow={!fantome} />;
  }
  return <RoundedBox args={f.taille as any} radius={Math.min(f.arrondi ?? 4, Math.min(...f.taille!) / 2.2)} smoothness={3}
    position={pos} material={materiau} castShadow={!fantome} receiveShadow={!fantome} />;
}

// Un bras complet. "source" donne les angles a afficher ; ils sont suivis
// en douceur a chaque image pour gommer le pas de 40 ms des mesures.
// "bout" est dessine dans le repere de la bride.
function Bras({ modele, source, fantome, repere, bout }:
  { modele: Modele; source: () => number[]; fantome?: THREE.Material; repere?: boolean; bout?: JSX.Element }) {
  const groupes = useRef<(THREE.Group | null)[]>([]);
  const affiche = useRef<number[] | null>(null);
  useFrame((_, dt) => {
    const q = source();
    if (!affiche.current) affiche.current = [...q];
    const k = fantome ? 1 : 1 - Math.exp(-dt / 0.05);
    modele.articulations.forEach((a, i) => {
      const g = groupes.current[i];
      if (!g || !a.axe) return;
      affiche.current![i] += (q[i] - affiche.current![i]) * k;
      const angle = (affiche.current![i] * (a.signe ?? 1) * Math.PI) / 180;
      if (a.axe === "z") g.rotation.set(0, 0, angle); else g.rotation.set(0, angle, 0);
    });
  });
  // Segments emboites : chaque articulation porte son segment et la suivante.
  const construire = (i: number): JSX.Element | null => {
    const a = modele.articulations[i];
    if (!a) return null;
    return (
      <group position={a.origine as any} ref={(g) => (groupes.current[i] = g)}>
        {a.axe ? (modele.segments[i + 1] ?? []).map((f, k) => <Piece key={k} f={f} fantome={fantome} />) : null}
        {!a.axe && repere ? <axesHelper args={[70]} /> : null}
        {!a.axe ? bout : null}
        {construire(i + 1)}
      </group>
    );
  };
  return (
    <group>
      {!fantome && (modele.segments[0] ?? []).map((f, k) => <Piece key={k} f={f} />)}
      {construire(0)}
    </group>
  );
}

function Fantome({ modele }: { modele: Modele }) {
  const materiau = useMemo(() => new THREE.MeshStandardMaterial({
    color: "#4cc9f0", transparent: true, opacity: 0.22, depthWrite: false, roughness: 0.6, emissive: "#4cc9f0", emissiveIntensity: 0.25,
  }), []);
  const groupe = useRef<THREE.Group>(null);
  useFrame(() => {
    const e = direct.etat;
    const cible = direct.apercu && e.mouvement === "tenue" ? direct.apercu.fin : e.cible;
    const ecart = Math.max(...cible.map((c, i) => Math.abs(c - e.q[i])));
    if (groupe.current) groupe.current.visible = e.etat !== "deconnecte" && ecart > 0.6;
  });
  return (
    <group ref={groupe}>
      <Bras modele={modele} fantome={materiau}
        source={() => (direct.apercu && direct.etat.mouvement === "tenue" ? direct.apercu.fin : direct.etat.cible)} />
    </group>
  );
}

const BLEU = "#4cc9f0", ROUGE = "#ff5d5d";
const peutGlisser = () => {
  const e = direct.etat;
  return e.etat === "actif" && (e.mouvement === "tenue" || e.mouvement === "jog");
};

// Boule a attraper au bout du bras. La faire glisser deplace le point vise :
// dans le plan de l'ecran, ou a la verticale seulement avec Maj. L'outil le
// rejoint en gardant son orientation, et va jusqu'au point ou on la lache.
// "repere" est le groupe du bras (millimetres, Z vers le haut).
function Poignee({ repere }: { repere: RefObject<THREE.Group> }) {
  const camera = useThree((s) => s.camera);
  const gl = useThree((s) => s.gl);
  const controles = useThree((s) => s.controls) as { enabled: boolean } | null;
  const boule = useRef<THREE.Group>(null);
  const survol = useRef(false);
  const fin = useRef<(() => void) | null>(null);
  useFrame(() => {
    if (!boule.current) return;
    boule.current.visible = peutGlisser();
    boule.current.scale.setScalar(direct.glisse ? 1.3 : survol.current ? 1.18 : 1);
  });
  useEffect(() => () => { fin.current?.(); document.body.style.cursor = ""; }, []);

  const attraper = (ev: ThreeEvent<PointerEvent>) => {
    if (!peutGlisser() || ev.button !== 0 || fin.current) return;
    ev.stopPropagation();
    const depart = boule.current!.getWorldPosition(new THREE.Vector3());
    const regard = camera.getWorldDirection(new THREE.Vector3());
    const plan = new THREE.Plane().setFromNormalAndCoplanarPoint(regard, depart);
    const aPlat = new THREE.Vector3(regard.x, 0, regard.z);
    const planVertical = aPlat.lengthSq() > 0.01
      ? new THREE.Plane().setFromNormalAndCoplanarPoint(aPlat.normalize(), depart) : null;
    const rayon = new THREE.Raycaster();
    const sous = (e: PointerEvent, p: THREE.Plane | null) => {
      if (!p) return null;
      const r = gl.domElement.getBoundingClientRect();
      rayon.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1,
        -((e.clientY - r.top) / r.height) * 2 + 1), camera);
      return rayon.ray.intersectPlane(p, new THREE.Vector3());
    };
    const prise = sous(ev.nativeEvent, plan), priseVerticale = sous(ev.nativeEvent, planVertical);
    const x0 = ev.nativeEvent.clientX, y0 = ev.nativeEvent.clientY;
    let dernierEnvoi = 0;
    const envoyer = (pos: number[]) => {
      dernierEnvoi = performance.now();
      ordre("viser_outil", { pos }, true).then((r) => {
        if (direct.glisse) direct.glisse.refus = r.ok ? r.limite ?? null : r.erreur;
      });
    };
    const deplacer = (e: PointerEvent) => {
      if (!peutGlisser()) return lacher();
      if (!direct.glisse && Math.hypot(e.clientX - x0, e.clientY - y0) < 3) return;   // simple clic
      let monde: THREE.Vector3 | null = null;
      if (e.shiftKey && priseVerticale) {
        const h = sous(e, planVertical);
        if (h) monde = depart.clone().setY(depart.y + h.y - priseVerticale.y);
      } else if (prise) {
        const h = sous(e, plan);
        if (h) monde = h.sub(prise).add(depart);
      }
      if (!monde || monde.distanceTo(depart) > 3) return;
      const mm = repere.current!.worldToLocal(monde);
      const pos = [mm.x, mm.y, Math.max(0, mm.z)].map((v) => Math.round(v * 10) / 10);
      direct.glisse = { pos, refus: direct.glisse?.refus ?? null };
      if (performance.now() - dernierEnvoi >= 50) envoyer(pos);
    };
    const lacher = () => {
      window.removeEventListener("pointermove", deplacer);
      window.removeEventListener("pointerup", lacher);
      window.removeEventListener("pointercancel", lacher);
      fin.current = null;
      if (controles) controles.enabled = true;
      document.body.style.cursor = survol.current ? "grab" : "";
      if (direct.glisse && peutGlisser()) envoyer(direct.glisse.pos);   // le dernier point compte
      direct.glisse = null;
    };
    window.addEventListener("pointermove", deplacer);
    window.addEventListener("pointerup", lacher);
    window.addEventListener("pointercancel", lacher);
    fin.current = lacher;
    if (controles) controles.enabled = false;
    document.body.style.cursor = "grabbing";
  };

  return (
    <group ref={boule}>
      <mesh renderOrder={20}>
        <sphereGeometry args={[13, 32, 20]} />
        <meshBasicMaterial color="#ff7a1a" transparent opacity={0.92} depthTest={false} />
      </mesh>
      <mesh renderOrder={19}>
        <sphereGeometry args={[19, 32, 20]} />
        <meshBasicMaterial color="#ff7a1a" transparent opacity={0.22} depthTest={false} depthWrite={false} />
      </mesh>
      {/* Zone de prise, plus large que la boule. */}
      <mesh onPointerDown={attraper}
        onPointerOver={() => { survol.current = true; if (peutGlisser() && !direct.glisse) document.body.style.cursor = "grab"; }}
        onPointerOut={() => { survol.current = false; if (!direct.glisse) document.body.style.cursor = ""; }}>
        <sphereGeometry args={[26, 16, 12]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>
    </group>
  );
}

// Point vise par l'outil : celui qu'on tient a la souris, sinon celui que le
// serveur poursuit. Un trait le relie a l'outil, un autre le descend au sol
// pour situer sa hauteur. Rouge : point hors d'atteinte ou trop bas ; l'outil
// va alors aussi loin que possible vers lui.
function Visee({ sol }: { sol: number }) {
  const boule = useRef<THREE.Mesh>(null);
  const matiere = useMemo(() => new THREE.MeshBasicMaterial({ color: BLEU, transparent: true, opacity: 0.9, depthTest: false }), []);
  const traits = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(12), 3));
    const t = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: BLEU, transparent: true, opacity: 0.75 }));
    t.frustumCulled = false;
    return t;
  }, []);
  useFrame(() => {
    const e = direct.etat, pos = direct.glisse ? direct.glisse.pos : e.but;
    const visible = !!pos && e.etat === "actif";
    traits.visible = visible;
    if (boule.current) boule.current.visible = visible;
    if (!visible || !pos || !boule.current) return;
    const couleur = direct.glisse?.refus ? ROUGE : BLEU;
    matiere.color.set(couleur);
    (traits.material as THREE.LineBasicMaterial).color.set(couleur);
    boule.current.position.set(pos[0], pos[1], pos[2]);
    const o = e.outil_mes, a = traits.geometry.attributes.position as THREE.BufferAttribute;
    a.setXYZ(0, o[0], o[1], o[2]); a.setXYZ(1, pos[0], pos[1], pos[2]);
    a.setXYZ(2, pos[0], pos[1], pos[2]); a.setXYZ(3, pos[0], pos[1], sol);
    a.needsUpdate = true;
  });
  return (
    <>
      <mesh ref={boule} material={matiere} renderOrder={21} visible={false}><sphereGeometry args={[7, 24, 16]} /></mesh>
      <primitive object={traits} />
    </>
  );
}

function Traces() {
  const d = useDirect();
  const parcouru = d.trace.length > 1 ? d.trace : null;
  const chemin = d.apercu ? d.apercu.trace : d.prevu;
  const prevu = chemin && chemin.length > 1 ? chemin : null;
  return (
    <>
      {prevu && <Line points={prevu as any} color="#4cc9f0" lineWidth={2} dashed dashSize={8} gapSize={6} transparent opacity={0.9} />}
      {parcouru && <Line points={parcouru as any} color="#ff7a1a" lineWidth={2.5} transparent opacity={0.95} />}
    </>
  );
}

export default function Scene({ modele }: { modele: Modele }) {
  useEffect(() => { THREE.ColorManagement.enabled = true; }, []);
  const repere = useRef<THREE.Group>(null);
  const l = modele.longueurs;
  const portee = (l.bras + l.avant_bras + l.main) / 1000;
  const sol = (modele.sol ?? 0) / 1000;   // la table, en metres
  return (
    <Canvas shadows dpr={[1, 2]} camera={{ position: [1.05, 0.72, 1.15], fov: 34, near: 0.05, far: 30 }}
      gl={{ antialias: true, alpha: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05 }}>
      <hemisphereLight args={["#dfe9ff", "#1b1f27", 0.55]} />
      <directionalLight position={[2.2, 3.4, 1.6]} intensity={2.4} castShadow shadow-mapSize={[2048, 2048]}
        shadow-camera-left={-1.2} shadow-camera-right={1.2} shadow-camera-top={1.4} shadow-camera-bottom={-0.6}
        shadow-camera-near={0.5} shadow-camera-far={8} shadow-bias={-0.0004} />
      <directionalLight position={[-2, 1.2, -1.5]} intensity={0.5} color="#9db8ff" />
      <Environment resolution={256} frames={1}>
        <color attach="background" args={["#0b0e13"]} />
        <Lightformer form="rect" intensity={3.2} position={[0, 4, 0]} rotation-x={Math.PI / 2} scale={[6, 6, 1]} />
        <Lightformer form="rect" intensity={1.6} position={[4, 1.5, 1]} rotation-y={-Math.PI / 2} scale={[4, 2.5, 1]} color="#ffe6cf" />
        <Lightformer form="rect" intensity={1.2} position={[-4, 1.5, -1]} rotation-y={Math.PI / 2} scale={[4, 2.5, 1]} color="#cfe0ff" />
        <Lightformer form="ring" intensity={1.5} position={[0, 2, -4]} scale={2.5} color="#ff9a55" />
      </Environment>

      <group ref={repere} rotation={[-Math.PI / 2, 0, 0]} scale={0.001}>
        <Bras modele={modele} source={() => direct.etat.q} repere bout={<Poignee repere={repere} />} />
        <Fantome modele={modele} />
        <Traces />
        <Visee sol={modele.sol ?? 0} />
      </group>

      {/* Portee maximale du bras, au sol. */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, sol + 0.0004, 0]}>
        <ringGeometry args={[portee - 0.0015, portee + 0.0015, 128]} />
        <meshBasicMaterial color="#4cc9f0" transparent opacity={0.28} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, sol - 0.0005, 0]} receiveShadow>
        <circleGeometry args={[6, 64]} />
        <shadowMaterial transparent opacity={0.35} />
      </mesh>
      <ContactShadows position={[0, sol + 0.0002, 0]} scale={2.2} blur={2.6} far={0.9} opacity={0.5} resolution={1024} frames={Infinity} />
      <Grid position={[0, sol, 0]} args={[10, 10]} cellSize={0.05} cellThickness={0.6} cellColor="#2a313c"
        sectionSize={0.25} sectionThickness={1} sectionColor="#3c4656" fadeDistance={4.5} fadeStrength={1.6} infiniteGrid />
      <OrbitControls makeDefault enableDamping dampingFactor={0.08} target={[0, 0.3, 0]} minDistance={0.4}
        maxDistance={4} maxPolarAngle={Math.PI / 2 - 0.02} />
    </Canvas>
  );
}
