// Online dienst voor de verjaardagsknuffels en de dagtellers (Cloudflare Worker met een D1-database).
// Bewaart zo weinig mogelijk: voornaam, dag en maand, en enkel als een ouder dat aanzet. IP-adressen worden niet opgeslagen.
const SOORTEN = ['beer', 'vos', 'konijn'];
const TELLERS = ['web', 'app', 'beurt']; // ook de kolommen van de tabel telling
const TALEN = { nl: 'Nederlands', fr: 'Frans', en: 'Engels' }, PERIODES = ['dag', 'maand', 'ooit'];
const MAX_JARIGEN = 12, MAX_KNUFFELS = 300, MAX_NIEUW = 300, GROEP = 30;
const BEWAAR_KNUFFEL = 14, BEWAAR_KIND = 400; // dagen
const PUSH = /^https:\/\/(fcm\.googleapis\.com|([\w-]+\.)*push\.apple\.com|([\w-]+\.)*push\.services\.mozilla\.com|([\w-]+\.)*notify\.windows\.com)\//;
const LELIJK = /kanker|tyfus|neuk|klootz|flikker|nikker|hitler|fuck|bitch|salope|putain|connard|encul|penis|vagina|seks|^(kkr|tering|hoer|slet|eikel|neger|shit|rape|porn|sex|merde)|^(kut|lul|pik|nazi|cunt|pute|dick)$/; // hele woorden waar ook echte namen zo beginnen (Kutay, Lulu, Nazim)

const nu = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Brussels' }).format(new Date());
const terug = (dag, n) => new Date(Date.parse(dag) - n * 864e5).toISOString().slice(0, 10);
const schrikkel = j => j % 4 === 0 && (j % 100 !== 0 || j % 400 === 0);
// wie op 29 februari jarig is, viert in andere jaren op de 28ste
export const dagen = dag => JSON.stringify(dag.endsWith('02-28') && !schrikkel(+dag.slice(0, 4)) ? ['02-28', '02-29'] : [dag.slice(5)]);
const b64 = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const tekst = t => new TextEncoder().encode(t);

class Fout extends Error { constructor(status, code) { super(code); this.status = status } }

async function hash(sleutel) {
  if (typeof sleutel !== 'string' || !/^[0-9a-f]{32}$/.test(sleutel)) throw new Fout(400, 'sleutel');
  return b64(await crypto.subtle.digest('SHA-256', tekst(sleutel)));
}
export function voornaam(x) {
  const n = String(x ?? '').normalize('NFC').trim().replace(/\s+/g, ' ');
  if (!/^\p{L}[\p{L}\p{M}'’ -]{0,19}$/u.test(n)) throw new Fout(400, 'naam');
  if (LELIJK.test(n.toLowerCase().normalize('NFD').replace(/[^a-z]/g, ''))) throw new Fout(400, 'naam');
  return n;
}
export function dagmaand(x) {
  const m = /^(\d\d)-(\d\d)$/.exec(x), d = m && new Date(Date.UTC(2024, m[1] - 1, +m[2]));
  if (!m || d.getUTCMonth() !== m[1] - 1 || d.getUTCDate() !== +m[2]) throw new Fout(400, 'dag');
  return x;
}

/* meldingen, zonder inhoud: het toestel vraagt zelf op wat er te tonen is */
let paar, bewijs = {};
async function vapid(env) {
  if (paar) return paar;
  const lees = () => env.DB.prepare("SELECT v FROM instelling WHERE k='vapid'").first('v');
  let v = await lees();
  if (!v) {
    const k = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
    v = JSON.stringify({ prive: await crypto.subtle.exportKey('jwk', k.privateKey), open: b64(await crypto.subtle.exportKey('raw', k.publicKey)) });
    await env.DB.prepare("INSERT OR IGNORE INTO instelling VALUES ('vapid', ?)").bind(v).run();
    v = await lees();
  }
  const { prive, open } = JSON.parse(v);
  return paar = { open, prive: await crypto.subtle.importKey('jwk', prive, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']) };
}
// geeft per toestel het antwoord van de meldingendienst terug, 0 als die niet bereikbaar was
async function stuur(env, toestellen, haast = 'normal') {
  if (!toestellen.length) return [];
  const { open, prive } = await vapid(env), weg = [];
  for (const o of new Set(toestellen.map(t => new URL(t.endpoint).origin))) {
    if (bewijs[o]?.tot > Date.now()) continue;
    const kop = b64(tekst('{"typ":"JWT","alg":"ES256"}')) + '.' + b64(tekst(JSON.stringify({ aud: o, exp: Math.floor(Date.now() / 1000) + 43200, sub: env.SITE })));
    bewijs[o] = { tot: Date.now() + 36e6, t: kop + '.' + b64(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, prive, tekst(kop))) };
  }
  const antwoord = await Promise.all(toestellen.map(async t => {
    try {
      const r = await fetch(t.endpoint, { method: 'POST', redirect: 'manual', headers: { TTL: '43200', Urgency: haast, Authorization: `vapid t=${bewijs[new URL(t.endpoint).origin].t}, k=${open}` } });
      if (r.status === 404 || r.status === 410) weg.push(t.endpoint);
      const reden = r.ok ? '' : (/"reason"\s*:\s*"(\w{1,40})"/.exec((await r.text()).slice(0, 500)) ?? [])[1] ?? '';
      return { status: r.status, reden };
    } catch { return { status: 0, reden: '' } }
  }));
  if (weg.length) await env.DB.prepare('DELETE FROM toestel WHERE endpoint IN (SELECT value FROM json_each(?))').bind(JSON.stringify(weg)).run();
  return antwoord;
}

const jarigen = (env, dag, ik) => env.DB.prepare(`SELECT id, naam FROM kind k WHERE dag IN (SELECT value FROM json_each(?)) AND sleutel <> ?
  ORDER BY (SELECT count(*) FROM knuffel WHERE naar = k.id), id LIMIT ${MAX_JARIGEN}`).bind(dagen(dag), ik);
const gekregen = (env, dag, ik) => env.DB.prepare(`SELECT nr, soort, n.naam FROM knuffel n JOIN kind k ON k.id = n.naar
  WHERE k.sleutel = ? AND n.dag >= ? ORDER BY nr`).bind(ik, terug(dag, BEWAAR_KNUFFEL));

const PADEN = {
  async '/sleutel'(env) { return { sleutel: (await vapid(env)).open } },

  // wie is er vandaag jarig, en kreeg dit kind zelf knuffels?
  async '/vandaag'(env, b) {
    const dag = nu(), ik = b.sleutel ? await hash(b.sleutel) : '';
    const [j, k, d, m] = await env.DB.batch([jarigen(env, dag, ik), gekregen(env, dag, ik),
      env.DB.prepare('SELECT gezien FROM kind WHERE sleutel = ?').bind(ik), env.DB.prepare('SELECT gezien, gevraagd FROM toestel WHERE sleutel = ?').bind(ik)]);
    const kind = d.results[0], toestel = m.results[0], q = [];
    if (kind && kind.gezien !== dag) q.push(env.DB.prepare('UPDATE kind SET gezien = ? WHERE sleutel = ?').bind(dag, ik));
    // de vraag verschijnt nu in het spel, dus daarna geen melding meer
    const gevraagd = j.results.length ? dag : toestel?.gevraagd;
    if (toestel && (toestel.gezien !== dag || toestel.gevraagd !== gevraagd)) q.push(env.DB.prepare('UPDATE toestel SET gezien = ?, gevraagd = ? WHERE sleutel = ?').bind(dag, gevraagd, ik));
    if (q.length) await env.DB.batch(q);
    return { dag, jarigen: j.results, knuffels: k.results, deelt: !!kind, meld: !!toestel };
  },

  async '/delen'(env, b) {
    const ik = await hash(b.sleutel), naam = voornaam(b.naam), md = dagmaand(b.dag), dag = nu();
    const r = await env.DB.prepare(`INSERT INTO kind (id, sleutel, naam, dag, gemaakt, gezien) SELECT ?1, ?2, ?3, ?4, ?5, ?5
      WHERE EXISTS (SELECT 1 FROM kind WHERE sleutel = ?2) OR (SELECT count(*) FROM kind WHERE gemaakt = ?5) < ${MAX_NIEUW}
      ON CONFLICT (sleutel) DO UPDATE SET naam = excluded.naam, dag = excluded.dag, gezien = excluded.gezien`)
      .bind(crypto.randomUUID(), ik, naam, md, dag).run();
    if (!r.meta.changes) throw new Fout(429, 'druk');
    return { naam };
  },

  // toestemming ingetrokken: alles van dit kind gaat meteen weg, ook de naam bij knuffels die het stuurde
  async '/stoppen'(env, b) {
    const ik = await hash(b.sleutel);
    await env.DB.batch([
      env.DB.prepare('DELETE FROM knuffel WHERE naar IN (SELECT id FROM kind WHERE sleutel = ?)').bind(ik),
      env.DB.prepare("UPDATE knuffel SET naam = '' WHERE van = ?").bind(ik),
      env.DB.prepare('DELETE FROM kind WHERE sleutel = ?').bind(ik)]);
    return {};
  },

  async '/knuffel'(env, b, ctx) {
    const ik = await hash(b.sleutel), dag = nu();
    if (!SOORTEN.includes(b.soort) || !Array.isArray(b.naar) || !b.naar.length || b.naar.length > MAX_JARIGEN) throw new Fout(400, 'knuffel');
    const naar = JSON.stringify(b.naar.map(String)), uur3 = Date.now() - 108e5;
    await env.DB.prepare(`INSERT OR IGNORE INTO knuffel (naar, van, naam, soort, dag)
      SELECT id, ?1, coalesce((SELECT naam FROM kind WHERE sleutel = ?1), ''), ?2, ?3 FROM kind k
      WHERE id IN (SELECT value FROM json_each(?4)) AND dag IN (SELECT value FROM json_each(?5)) AND sleutel <> ?1
      AND (SELECT count(*) FROM knuffel WHERE naar = k.id AND dag = ?3) < ${MAX_KNUFFELS}`).bind(ik, b.soort, dag, naar, dagen(dag)).run();
    // hoogstens om de 3 uur een melding bij de jarige, geteld vanaf de laatste die echt naar een toestel ging
    const { results } = await env.DB.prepare(`UPDATE kind SET gemeld = ?1 WHERE id IN (SELECT naar FROM knuffel WHERE van = ?2 AND dag = ?3)
      AND id IN (SELECT value FROM json_each(?4)) AND gemeld < ?5 AND sleutel IN (SELECT sleutel FROM toestel) RETURNING sleutel`).bind(Date.now(), ik, dag, naar, uur3).all();
    if (results.length) ctx.waitUntil(env.DB.prepare('SELECT endpoint FROM toestel WHERE sleutel IN (SELECT value FROM json_each(?))')
      .bind(JSON.stringify(results.map(r => r.sleutel))).all().then(t => stuur(env, t.results, 'high')));
    return {};
  },

  async '/melding'(env, b) {
    const ik = await hash(b.sleutel), e = String(b.endpoint ?? '');
    if (e.length > 1000 || !(PUSH.test(e) || env.PUSH_TEST && e.startsWith(env.PUSH_TEST))) throw new Fout(400, 'endpoint');
    await env.DB.prepare('INSERT INTO toestel (sleutel, endpoint, gezien) VALUES (?1, ?2, ?3) ON CONFLICT (sleutel) DO UPDATE SET endpoint = ?2, gezien = ?3').bind(ik, e, nu()).run();
    return {};
  },
  // proefmelding naar het eigen toestel, met het antwoord van de meldingendienst
  async '/proef'(env, b) {
    const { results } = await env.DB.prepare('SELECT endpoint FROM toestel WHERE sleutel = ?').bind(await hash(b.sleutel)).all();
    return { toestel: results.length > 0, ...(await stuur(env, results, 'high'))[0] };
  },
  async '/geenmelding'(env, b) {
    await env.DB.prepare('DELETE FROM toestel WHERE sleutel = ?').bind(await hash(b.sleutel)).run();
    return {};
  },

  // een melding kwam aan: wat moet het toestel tonen?
  async '/bericht'(env, b) {
    const dag = nu(), ik = await hash(b.sleutel);
    const [k, j] = await env.DB.batch([env.DB.prepare('SELECT 1 FROM knuffel n JOIN kind k ON k.id = n.naar WHERE k.sleutel = ? AND n.dag = ? LIMIT 1').bind(ik, dag), jarigen(env, dag, ik)]);
    return { knuffel: k.results.length > 0, jarigen: j.results.map(x => x.naam) };
  },

  // telt er één bij het totaal van vandaag, zonder te bewaren van wie dat komt
  async '/tel'(env, b) {
    if (b.wat === 'speler') return speler(env, b);
    if (!TELLERS.includes(b.wat)) throw new Fout(400, 'wat');
    await env.DB.prepare(`INSERT INTO telling (dag, ${b.wat}) VALUES (?, 1) ON CONFLICT (dag) DO UPDATE SET ${b.wat} = ${b.wat} + 1`).bind(nu()).run();
    return {};
  }
};

// een toestel speelt voor het eerst vandaag, deze maand of ooit. Dat houdt het toestel zelf bij, dus hier komt er enkel één bij per taal.
async function speler(env, b) {
  if (!Object.hasOwn(TALEN, String(b.taal)) || !Array.isArray(b.nieuw)) throw new Fout(400, 'speler');
  const dag = nu(), wanneer = { dag, maand: dag.slice(0, 7), ooit: 'ooit' }, nieuw = PERIODES.filter(x => b.nieuw.includes(x));
  if (!nieuw.length) throw new Fout(400, 'speler');
  await env.DB.batch(nieuw.map(x => env.DB.prepare('INSERT INTO speler VALUES (?, ?, 1) ON CONFLICT (periode, taal) DO UPDATE SET aantal = aantal + 1').bind(wanneer[x], String(b.taal))));
  return {};
}

/* overzicht voor de maker van het spel, enkel met de geheime code in het adres */
async function cijfers(env, code) {
  const kop = { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Robots-Tag': 'noindex' };
  if (!code || code !== await env.DB.prepare("SELECT v FROM instelling WHERE k='cijfers'").first('v')) return new Response('Deze link klopt niet.', { status: 403, headers: { ...kop, 'Content-Type': 'text/plain; charset=utf-8' } });
  const dag = nu(), [r, s, q, e] = await env.DB.batch([env.DB.prepare('SELECT * FROM telling WHERE dag > ? ORDER BY dag').bind(terug(dag, 60)),
    env.DB.prepare('SELECT min(dag) AS dag, total(web) AS web, total(app) AS app, total(beurt) AS beurt FROM telling'),
    env.DB.prepare("SELECT * FROM speler WHERE length(periode) < 10 OR periode > ?").bind(terug(dag, 60)),
    env.DB.prepare('SELECT min(periode) AS dag FROM speler WHERE length(periode) = 10')]);
  const per = Object.fromEntries(r.results.map(x => [x.dag, x])), som = s.results[0], getal = n => Math.round(n ?? 0).toLocaleString('nl-BE');
  const datum = (d, o) => new Date(d).toLocaleDateString('nl-BE', { timeZone: 'UTC', day: 'numeric', month: 'short', ...o });
  const spelers = {}; // periode → aantal per taal
  for (const x of q.results) (spelers[x.periode] ??= {})[x.taal] = x.aantal;
  const samen = x => Object.values(x ?? {}).reduce((a, n) => a + n, 0), periodes = Object.keys(spelers).sort(), begin = e.results[0].dag;
  const cel = n => `<td>${n}</td>`, rij = (naam, x, sp) => `<tr><th scope="row">${naam}</th>${cel(sp)}${['beurt', 'web', 'app'].map(k => cel(getal(x?.[k]))).join('')}</tr>`;
  const taalrij = (naam, x) => `<tr><th scope="row">${naam}</th>${cel(getal(samen(x)))}${Object.keys(TALEN).map(k => cel(getal(x?.[k]))).join('')}</tr>`;
  const maanden = periodes.filter(x => x.length === 7).reverse().slice(0, 12).map(m => taalrij(new Date(m + '-01').toLocaleDateString('nl-BE', { timeZone: 'UTC', month: 'long', year: 'numeric' }), spelers[m])).join('');
  let rijen = '';
  for (let i = 0; i < 60 && terug(dag, i) >= (som.dag ?? dag); i++) rijen += rij(i ? datum(terug(dag, i), { weekday: 'short' }) : 'Vandaag', per[terug(dag, i)], begin && terug(dag, i) >= begin ? getal(samen(spelers[terug(dag, i)])) : '–');
  return new Response(`<!DOCTYPE html><html lang="nl-BE"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cijfers van De Getallenstraat</title>
<style>:root{color-scheme:light dark}body{font:17px/1.5 system-ui,sans-serif;max-width:640px;margin:auto;padding:16px;background:light-dark(#fff,#15303a);color:light-dark(#16323c,#f3fafb)}h1{font-size:26px;line-height:1.2;margin:8px 0}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}h2{font-size:21px;margin:28px 0 4px}th,td{padding:8px 3px;text-align:right;border-bottom:1px solid light-dark(#cfe0e3,#38606b)}th:first-child{text-align:left}thead th{vertical-align:bottom;line-height:1.2;font-size:14px}tbody th{font-weight:400}tbody tr:first-child>*{font-weight:700;background:light-dark(#e3f3f4,#214753)}ul{padding-left:1.2em}</style>
<h1>Cijfers van De Getallenstraat</h1>
<h2>Verschillende spelers per taal</h2><table id="spelers"><thead><tr><th scope="col">Periode</th><th scope="col">Samen</th>${Object.values(TALEN).map(x => `<th scope="col">${x}</th>`).join('')}</tr></thead><tbody>${taalrij('Totaal', spelers.ooit)}${taalrij('Vandaag', spelers[dag])}${maanden}</tbody></table>
<h2>Per dag</h2><table id="dagen"><thead><tr><th scope="col">Dag</th><th scope="col">Spelers</th><th scope="col">Speel&shy;beurten</th><th scope="col">Nieuw in browser</th><th scope="col">Nieuw als app</th></tr></thead><tbody>${rij('Totaal' + (som.dag ? ` sinds ${datum(som.dag, { year: 'numeric' })}` : ''), som, '–')}${rijen}</tbody></table>
<ul><li><b>Speler:</b> een toestel waarop minstens één vraag beantwoord is${begin ? `, geteld sinds ${datum(begin, { year: 'numeric' })}` : ''}. Elk toestel telt één keer per dag, één keer per maand en één keer in het totaal, in de taal van dat moment. Tel de dagen dus niet op: wie elke dag speelt, staat bij elke dag.</li><li>Kinderen die een toestel delen, tellen als één speler. Wie op twee toestellen speelt, of op een iPhone in de browser én via het icoon, telt als twee.</li><li><b>Nieuw in browser:</b> toestellen die het spel voor het eerst op de website openden.</li><li><b>Nieuw als app:</b> toestellen die het spel voor het eerst via het icoon op het beginscherm openden. Wie eerst de website opende, telt in allebei de kolommen.</li><li><b>Speelbeurt:</b> er is minstens één vraag beantwoord. Na een half uur zonder antwoord begint een nieuwe beurt.</li></ul>
<p>Het blijft een schatting. Verwijderen telt niet af, opnieuw installeren telt weer mee en spelen zonder internet telt niet mee.</p></html>`, { headers: kop });
}

export default {
  async fetch(req, env, ctx) {
    const van = req.headers.get('Origin') ?? '', url = new URL(req.url);
    if (req.method === 'GET' && url.pathname === '/') return new Response('De verjaardagsdienst van De Getallenstraat werkt.');
    if (req.method === 'GET' && url.pathname === '/cijfers') {
      if (!(await env.REM.limit({ key: req.headers.get('CF-Connecting-IP') ?? '' })).success) return new Response('Probeer het over een minuut opnieuw.', { status: 429 });
      return cijfers(env, url.searchParams.get('code'));
    }
    if (!env.ORIGINS.split(' ').includes(van)) return new Response(null, { status: 403 });
    const kop = { 'Access-Control-Allow-Origin': van, Vary: 'Origin', 'Cache-Control': 'no-store' };
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...kop, 'Access-Control-Allow-Methods': 'POST', 'Access-Control-Allow-Headers': 'Content-Type', 'Access-Control-Max-Age': '86400' } });
    const doe = Object.hasOwn(PADEN, url.pathname) && PADEN[url.pathname];
    try {
      if (!doe || req.method !== 'POST') throw new Fout(404, 'pad');
      if (!(await env.REM.limit({ key: req.headers.get('CF-Connecting-IP') ?? '' })).success) throw new Fout(429, 'druk');
      const t = await req.text();
      if (t.length > 4000) throw new Fout(413, 'groot');
      let b;
      try { b = JSON.parse(t) } catch { }
      if (!b || typeof b !== 'object') throw new Fout(400, 'json');
      return Response.json(await doe(env, b, ctx), { headers: kop });
    } catch (e) {
      return Response.json({ fout: e instanceof Fout ? e.message : 'dienst' }, { status: e instanceof Fout ? e.status : 500, headers: kop });
    }
  },

  async scheduled(ev, env) {
    const dag = nu();
    if (new Date(ev.scheduledTime).getUTCMinutes() === 0) await env.DB.batch([
      env.DB.prepare('DELETE FROM knuffel WHERE dag < ?').bind(terug(dag, BEWAAR_KNUFFEL)),
      env.DB.prepare('DELETE FROM kind WHERE gezien < ?').bind(terug(dag, BEWAAR_KIND)),
      env.DB.prepare('DELETE FROM toestel WHERE gezien < ?').bind(terug(dag, BEWAAR_KIND))]);
    // eerst aanduiden, dan versturen: liever een melding te weinig dan twee keer dezelfde
    const { results } = await env.DB.prepare(`UPDATE toestel SET gevraagd = ?1 WHERE sleutel IN (SELECT t.sleutel FROM toestel t WHERE t.gevraagd <> ?1
      AND EXISTS (SELECT 1 FROM kind k WHERE k.dag IN (SELECT value FROM json_each(?2)) AND k.sleutel <> t.sleutel) LIMIT ${GROEP}) RETURNING endpoint`).bind(dag, dagen(dag)).all();
    await stuur(env, results);
  }
};
