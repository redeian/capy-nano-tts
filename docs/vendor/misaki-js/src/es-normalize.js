// Experimental Spanish number expansion. Common dates, currencies and units
// are handled below; unrecognized ambiguous formats fail rather than guess.
const small = ['cero','uno','dos','tres','cuatro','cinco','seis','siete','ocho','nueve','diez','once',
  'doce','trece','catorce','quince','dieciséis','diecisiete','dieciocho','diecinueve','veinte',
  'veintiuno','veintidós','veintitrés','veinticuatro','veinticinco','veintiséis','veintisiete','veintiocho','veintinueve'];
const tens = ['', '', '', 'treinta','cuarenta','cincuenta','sesenta','setenta','ochenta','noventa'];
const hundreds = ['', 'ciento','doscientos','trescientos','cuatrocientos','quinientos','seiscientos','setecientos','ochocientos','novecientos'];

export function cardinal(n) {
  if (!Number.isSafeInteger(n) || n < 0 || n >= 1_000_000_000) throw new RangeError('number out of range');
  if (n < 30) return small[n];
  if (n < 100) return tens[Math.floor(n / 10)] + (n % 10 ? ` y ${small[n % 10]}` : '');
  if (n === 100) return 'cien';
  if (n < 1000) return hundreds[Math.floor(n / 100)] + (n % 100 ? ` ${cardinal(n % 100)}` : '');
  if (n < 1_000_000) {
    const thousands = Math.floor(n / 1000), rest = n % 1000;
    return (thousands === 1 ? 'mil' : `${apocope(cardinal(thousands))} mil`) + (rest ? ` ${cardinal(rest)}` : '');
  }
  const millions = Math.floor(n / 1_000_000), rest = n % 1_000_000;
  return (millions === 1 ? 'un millón' : `${apocope(cardinal(millions))} millones`) + (rest ? ` ${cardinal(rest)}` : '');
}

function apocope(value) {
  return value.replace(/veintiuno$/u, 'veintiún').replace(/\buno$/u, 'un');
}

export function expandIntegers(text) {
  // Refuse ambiguous formats instead of silently turning 1,25 into "one, 25".
  if (/\d[.,:/]\d/u.test(text)) throw new Error('numeric format requires context-aware normalization');
  return text.replace(/\b\d+\b/gu, (value) => cardinal(Number(value)));
}

const months = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
export function normalizeNumbers(text) {
  let out = text.replace(/\b(\d{1,2})\/(\d{1,2})\/(\d{4})\b/gu, (all, day, month, year) => {
    const m = Number(month), d = Number(day), y = Number(year);
    const date = new Date(Date.UTC(y, m - 1, d));
    if (date.getUTCFullYear() !== y || date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) throw new Error('invalid date');
    return `${cardinal(d)} de ${months[m - 1]} de ${cardinal(y)}`;
  });
  out = out.replace(/\b([01]?\d|2[0-3]):([0-5]\d)\b/gu, (_, h, m) => `${cardinal(Number(h))}${Number(m) ? ` y ${cardinal(Number(m))}` : ' en punto'}`);
  out = out.replace(/(?<![\p{L}\p{N}])-(?=\d)/gu, 'menos ');
  out = out.replace(/\b([1-9]|10)\.([ºª])/gu, (_, n, gender) => {
    const forms = ['primero','segundo','tercero','cuarto','quinto','sexto','séptimo','octavo','noveno','décimo'];
    const form = forms[Number(n) - 1];
    return gender === 'ª' ? form.slice(0, -1) + 'a' : form;
  });
  out = out.replace(/\b\d{1,3}(?:\.\d{3})+(?=\D|$)/gu, value => value.replaceAll('.', ''));
  const currency = (_, euros, cents) => {
    const amount = Number(euros);
    const millions = amount >= 1_000_000 && amount % 1_000_000 === 0 ? ' de' : '';
    const spoken = amount === 1 ? 'un euro' : `${apocope(cardinal(amount))}${millions} euros`;
    if (!cents || Number(cents) === 0) return spoken;
    const n = Number(cents.padEnd(2, '0'));
    return `${spoken} con ${n === 1 ? 'un céntimo' : `${apocope(cardinal(n))} céntimos`}`;
  };
  out = out.replace(/(?<![\d.,])(\d+)(?:,(\d{1,2}))?\s*€/gu, currency);
  out = out.replace(/€\s*(\d+)(?:,(\d{1,2}))?(?![\d,])/gu, currency);
  const foreignCurrency = (unit, centUnit) => (_, whole, fraction) => {
    const n = Number(whole);
    const feminine = unit[0] === 'libra' && !(n >= 1_000_000 && n % 1_000_000 === 0);
    const prefix = feminine ? cardinal(n).replace(/quinientos\b/gu, 'quinientas').replace(/cientos\b/gu, 'cientas').replace(/uno$/u, 'una') : apocope(cardinal(n));
    const singular = n === 1 ? unit[0] : unit[1];
    const de = n >= 1_000_000 && n % 1_000_000 === 0 ? ' de' : '';
    const cents = fraction ? Number(fraction.padEnd(2, '0')) : 0;
    return `${prefix}${de} ${singular}` + (cents ? ` con ${cents === 1 ? 'un' : apocope(cardinal(cents))} ${centUnit[cents === 1 ? 0 : 1]}` : '');
  };
  for (const [symbol, unit, cents] of [['$', ['dólar','dólares'], ['centavo','centavos']], ['£', ['libra','libras'], ['penique','peniques']]]) {
    const escaped = symbol === '$' ? '\\$' : symbol;
    const render = foreignCurrency(unit, cents);
    out = out.replace(new RegExp(`(?<![\\d.,])(\\d+)(?:,(\\d{1,2}))?\\s*${escaped}`, 'gu'), render);
    out = out.replace(new RegExp(`${escaped}\\s*(\\d+)(?:,(\\d{1,2}))?(?![\\d,])`, 'gu'), render);
  }
  out = out.replace(/\b(\d+),(\d+)\s*%/gu, (_, n, d) => `${cardinal(Number(n))} coma ${[...d].map(x => cardinal(Number(x))).join(' ')} por ciento`);
  out = out.replace(/\b(\d+)\s*%/gu, (_, n) => `${cardinal(Number(n))} por ciento`);
  out = out.replace(/\b(\d+)\s*°\s*[Cc]\b/gu, (_, n) => {
    const count = Number(n);
    return count === 1 ? 'un grado celsius' : `${apocope(cardinal(count))} grados celsius`;
  });
  out = out.replace(/\b(\d+),(\d+)\s*(km|kg|cm|mm|m|g|l)\b/gu, (_, n, d, unit) => {
    const forms = {km:'kilómetros',kg:'kilogramos',cm:'centímetros',mm:'milímetros',m:'metros',g:'gramos',l:'litros'};
    return `${cardinal(Number(n))} coma ${[...d].map(x => cardinal(Number(x))).join(' ')} ${forms[unit]}`;
  });
  out = out.replace(/\b(\d+)\s*(km|kg|cm|mm|m|g|l)\b/gu, (_, n, unit) => {
    const forms = {km:['kilómetro','kilómetros'],kg:['kilogramo','kilogramos'],cm:['centímetro','centímetros'],
      mm:['milímetro','milímetros'],m:['metro','metros'],g:['gramo','gramos'],l:['litro','litros']};
    const count = Number(n);
    const millions = count >= 1_000_000 && count % 1_000_000 === 0 ? ' de' : '';
    return `${apocope(cardinal(count))}${millions} ${forms[unit][count === 1 ? 0 : 1]}`;
  });
  out = out.replace(/\b(\d+),(\d+)\b/gu, (_, n, d) => `${cardinal(Number(n))} coma ${[...d].map(x => cardinal(Number(x))).join(' ')}`);
  return expandIntegers(out);
}

const letterNames = { A:'a', B:'be', C:'ce', D:'de', E:'e', F:'efe', G:'ge', H:'hache', I:'i', J:'jota', K:'ka',
  L:'ele', M:'eme', N:'ene', Ñ:'eñe', O:'o', P:'pe', Q:'cu', R:'erre', S:'ese', T:'te', U:'u', V:'uve',
  W:'uve doble', X:'equis', Y:'i griega', Z:'zeta' };

export function expandAcronyms(text) {
  // Headlines are often entirely uppercase; do not read every word as initials.
  const words = text.match(/\p{L}+/gu) ?? [];
  const caps = words.filter(w => w.length >= 2 && w === w.toUpperCase()).length;
  if (words.length >= 3 && caps / words.length >= 0.8) return text;
  const ordinary = new Set(['AL','DE','DEL','EL','EN','LA','LAS','LOS','NO','POR','QUE','SE','UN','UNA','Y']);
  return text.replace(/(?<!\p{L})[A-ZÑ]{2,5}(?!\p{L})/gu, (word) =>
    ordinary.has(word) ? word : [...word].map(c => letterNames[c]).join(' '));
}

export function normalizeTerms(text) {
  const spell = (value) => [...value.toUpperCase()].map(c => {
    if (letterNames[c]) return letterNames[c];
    if (/\d/u.test(c)) return cardinal(Number(c));
    return ({ '.':'punto', '-':'guion', '_':'guion bajo', '+':'más', '%':'por ciento' })[c] ?? c;
  }).join(' ');
  let out = text.replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/giu, (email) => {
    const [local, domain] = email.split('@');
    return `${spell(local)} arroba ${spell(domain)}`;
  });
  out = out.replace(/\b(?:https?:\/\/)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}\b/giu, (url) => {
    return spell(url.replace(/^https?:\/\//iu, ''));
  });
  return out.replace(/\b(?:Sr|Sra|Srta|Dr|Dra)\.(?=\s|$)/gu, (abbr) => ({
    'Sr.':'señor', 'Sra.':'señora', 'Srta.':'señorita', 'Dr.':'doctor', 'Dra.':'doctora',
  })[abbr]);
}
