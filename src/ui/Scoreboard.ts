import { type Fighter, type Match, PLAYER, TEAMS, type Team } from '../game/Match';
import { el, svg } from './dom';

/** A team's mark: its color and its shape. */
export function teamMark(t: Team): SVGSVGElement {
  const shape = t.shape === 'circle' ? '<circle cx="12" cy="12" r="8"/>' : '<path d="M12 2 22 12 12 22 2 12z"/>';
  return svg(`<svg class="mark" viewBox="0 0 24 24" aria-hidden="true"><g fill="${t.color}" stroke="#fff" stroke-width="2">${shape}</g></svg>`);
}

function table(rows: Fighter[], caption: Node[], cls = ''): HTMLElement {
  const t = el('table', `scores ${cls}`);
  el('caption', '', { parent: t }, ...caption);
  const head = el('tr', '', { parent: el('thead', '', { parent: t }) });
  for (const h of ['Fighter', 'Kills', 'Deaths', 'Assists']) el('th', '', { parent: head, text: h, attrs: { scope: 'col' } });
  const body = el('tbody', '', { parent: t });
  for (const f of rows) {
    const tr = el('tr', `${f.id === PLAYER ? 'you' : ''}${f.alive ? '' : ' down'}`, { parent: body });
    el('th', '', { parent: tr, text: f.name, attrs: { scope: 'row' } });
    for (const n of [f.kills, f.deaths, f.assists]) el('td', '', { parent: tr, text: String(n) });
  }
  return t;
}

/** Everybody's kills, deaths and assists, best first. */
export function scoreTables(m: Match): HTMLElement {
  const box = el('div', `boards${m.rules.teams ? ' two' : ''}`);
  if (m.rules.teams) {
    TEAMS.forEach((t, side) => box.append(table(m.ranking(side), [teamMark(t), document.createTextNode(t.name), el('b', '', { text: String(m.scores[side]) })], side ? 'b' : 'a')));
  } else {
    box.append(table(m.ranking(), [document.createTextNode(`First to ${m.rules.target}`)]));
  }
  return box;
}

export const ordinal = (n: number): string => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] ?? 'th'}`;

export const clockText = (seconds: number): string => {
  const t = Math.max(0, Math.ceil(seconds));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`;
};
