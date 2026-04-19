import argparse
from collections import defaultdict
from heapq import heappop, heappush

from flask import Flask, jsonify, request

from potbot.db import connect

app = Flask(__name__)

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>potbot — ledger</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@300..900&family=JetBrains+Mono:wght@400;500;700&family=Source+Serif+4:ital,opsz,wght@0,8..60,200..900;1,8..60,200..900&display=swap" rel="stylesheet">
<style>
  :root {
    --paper:        #ede8d6;
    --paper-2:      #e3ddc7;
    --ink:          #0e0e0e;
    --ink-2:        #2a2a2a;
    --muted:        #6e6e6e;
    --rule:         #d4cdb6;
    --rule-strong:  #b8b09a;
    --green:        #21c25a;
    --green-deep:   #16a34a;
    --debit:        #d2402d;
    --debit-deep:   #a8311f;
    --void:         #9a9a9a;
  }
  * { box-sizing: border-box; }
  html, body { background: var(--paper); }
  body {
    margin: 0;
    color: var(--ink);
    font-family: 'Geist', system-ui, sans-serif;
    font-weight: 400;
    font-feature-settings: "ss01", "cv11";
    min-height: 100vh;
  }
  /* The signature top black band */
  .topbar {
    height: 14px;
    background: var(--ink);
    width: 100%;
  }
  .wrap { position: relative; z-index: 1; max-width: 1480px; margin: 0 auto; padding: 36px 44px 64px; }

  /* MASTHEAD */
  .masthead {
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: start;
    gap: 24px;
    padding-bottom: 18px;
  }
  .kicker {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.18em;
    color: var(--muted);
  }
  .kicker .sep { color: var(--rule-strong); margin: 0 10px; }
  .brand {
    display: flex; align-items: flex-end; gap: 0;
    margin-top: 14px;
  }
  .brand .logo {
    font-family: 'Geist', sans-serif;
    font-weight: 800;
    font-size: 96px;
    line-height: 0.85;
    letter-spacing: -0.045em;
    color: var(--ink);
  }
  .brand .logo .dot {
    display: inline-block;
    width: 18px; height: 18px;
    background: var(--green);
    margin-left: 8px;
    transform: translateY(-4px);
  }
  .tagline {
    margin-top: 18px;
    font-family: 'Geist', sans-serif;
    font-weight: 400;
    font-size: 22px;
    color: var(--ink);
    max-width: 620px;
    line-height: 1.3;
    letter-spacing: -0.01em;
  }
  .tagline em {
    font-family: 'Source Serif 4', serif;
    font-style: italic;
    font-weight: 400;
    font-variation-settings: "opsz" 60;
  }
  .controls {
    display: flex; flex-direction: column; align-items: flex-end;
    gap: 10px;
    padding-top: 4px;
  }
  .pill {
    display: inline-flex; align-items: center; gap: 9px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--ink);
    border: 1.5px solid var(--ink);
    border-radius: 999px;
    padding: 9px 16px;
    background: transparent;
  }
  .pill.live { border-color: var(--green-deep); color: var(--ink-2); }
  .live-dot {
    width: 8px; height: 8px; border-radius: 50%;
    background: var(--green);
    box-shadow: 0 0 0 0 rgba(33,194,90,0.55);
    animation: pulse 1.6s ease-out infinite;
  }
  @keyframes pulse {
    0%   { box-shadow: 0 0 0 0 rgba(33,194,90,0.55); }
    70%  { box-shadow: 0 0 0 9px rgba(33,194,90,0); }
    100% { box-shadow: 0 0 0 0 rgba(33,194,90,0); }
  }
  .select-wrap {
    position: relative;
    border: 1.5px solid var(--ink);
    border-radius: 999px;
    background: transparent;
    padding: 9px 36px 9px 18px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
  }
  .select-wrap::after {
    content: "▾"; position: absolute; right: 16px; top: 50%; transform: translateY(-50%);
    font-size: 10px; color: var(--ink); pointer-events: none;
  }
  select {
    appearance: none; background: transparent; border: 0; outline: 0;
    font: inherit; color: var(--ink); padding-right: 14px; cursor: pointer; min-width: 200px;
    text-transform: uppercase; letter-spacing: 0.1em;
  }

  /* HERO STATS */
  .stats {
    display: grid;
    grid-template-columns: 1.5fr 1fr 1fr 1fr;
    gap: 0;
    border-top: 1.5px solid var(--ink);
    border-bottom: 1.5px solid var(--ink);
    margin: 22px 0 32px;
  }
  .stat {
    padding: 26px 26px 26px 0;
    border-right: 1px solid var(--rule);
    position: relative;
  }
  .stat:first-child { padding-right: 32px; }
  .stat:last-child { border-right: 0; padding-right: 0; padding-left: 26px; }
  .stat:not(:first-child) { padding-left: 26px; }
  .stat .label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.2em;
    color: var(--muted);
    margin-bottom: 14px;
  }
  .stat .value {
    font-family: 'Geist', sans-serif;
    font-weight: 700;
    font-size: 52px;
    line-height: 0.95;
    letter-spacing: -0.035em;
    color: var(--ink);
    font-variant-numeric: tabular-nums lining-nums;
  }
  .stat .value .unit {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 400;
    font-size: 13px;
    color: var(--muted);
    margin-left: 8px;
    letter-spacing: 0.05em;
    text-transform: uppercase;
  }
  .stat .sub {
    margin-top: 10px;
    font-family: 'Source Serif 4', serif;
    font-style: italic;
    font-size: 14px;
    color: var(--muted);
  }

  /* COLUMNS */
  main { display: grid; grid-template-columns: 1.05fr 1.2fr 1fr; gap: 0; }
  section.col {
    padding: 24px 26px;
    border-right: 1px solid var(--rule);
    min-height: 60vh;
  }
  section.col:first-child { padding-left: 0; }
  section.col:last-child { border-right: 0; padding-right: 0; }
  .col-head {
    display: flex; align-items: baseline; justify-content: space-between;
    margin-bottom: 22px; padding-bottom: 12px;
    border-bottom: 1.5px solid var(--ink);
  }
  .col-head h2 {
    font-family: 'Geist', sans-serif;
    font-weight: 700;
    font-size: 26px;
    margin: 0;
    letter-spacing: -0.025em;
    color: var(--ink);
  }
  .col-head h2 .accent {
    color: var(--green-deep);
  }
  .col-head .count {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px; text-transform: uppercase; letter-spacing: 0.18em;
    color: var(--muted);
  }

  /* LEDGER (expenses) */
  .ledger { display: flex; flex-direction: column; }
  .row {
    display: grid;
    grid-template-columns: 36px 1fr auto;
    gap: 14px;
    padding: 14px 0;
    border-bottom: 1px solid var(--rule);
    align-items: baseline;
  }
  .row.fresh {
    animation: enter 0.45s ease both, flash 1.8s ease-out 0.2s;
  }
  @keyframes enter { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
  @keyframes flash {
    0%   { background-color: rgba(33,194,90,0.22); }
    100% { background-color: transparent; }
  }
  .row .id {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px; color: var(--muted); padding-top: 4px;
    letter-spacing: 0.05em;
  }
  .row .body .who {
    font-family: 'Geist', sans-serif;
    font-weight: 600;
    font-size: 18px;
    letter-spacing: -0.015em;
    color: var(--ink);
  }
  .row .body .who .arrow {
    color: var(--green-deep); margin: 0 7px; font-weight: 500;
  }
  .row .body .note {
    font-family: 'Source Serif 4', serif;
    font-style: italic;
    font-weight: 400;
    color: var(--muted);
    font-size: 14px;
    margin-top: 3px;
  }
  .row .amt {
    font-family: 'Geist', sans-serif;
    font-weight: 700;
    font-size: 17px;
    color: var(--ink);
    font-variant-numeric: tabular-nums lining-nums;
    text-align: right;
    white-space: nowrap;
    letter-spacing: -0.01em;
  }
  .row .amt .ccy {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px; color: var(--muted); margin-left: 5px; letter-spacing: 0.08em;
    font-weight: 400;
  }

  /* SETTLE column */
  .transfer {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    gap: 16px;
    align-items: center;
    padding: 18px 0;
    border-bottom: 1px solid var(--rule);
  }
  .transfer .who {
    font-family: 'Geist', sans-serif;
    font-weight: 700;
    font-size: 24px;
    letter-spacing: -0.025em;
    line-height: 1;
  }
  .transfer .from { text-align: right; color: var(--debit-deep); }
  .transfer .to   { text-align: left;  color: var(--green-deep); }
  .transfer .who .role {
    display: block;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 400;
    font-size: 9px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .transfer .arrow-col {
    display: flex; flex-direction: column; align-items: center; gap: 6px;
    min-width: 110px;
  }
  .transfer .arrow {
    width: 100%; height: 1.5px; background: var(--ink); position: relative;
  }
  .transfer .arrow::after {
    content: ""; position: absolute; right: -1px; top: 50%;
    width: 9px; height: 9px;
    border-top: 1.5px solid var(--ink); border-right: 1.5px solid var(--ink);
    transform: translateY(-50%) rotate(45deg);
  }
  .transfer .pay {
    font-family: 'Geist', sans-serif;
    font-size: 19px;
    font-weight: 700;
    color: var(--ink);
    font-variant-numeric: tabular-nums lining-nums;
    letter-spacing: -0.015em;
  }
  .transfer .pay .ccy {
    font-size: 10px; color: var(--muted); margin-left: 5px;
    letter-spacing: 0.08em; font-family: 'JetBrains Mono', monospace; font-weight: 400;
  }

  .balances { margin-top: 26px; padding-top: 20px; border-top: 1.5px solid var(--ink); }
  .balances .label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px; letter-spacing: 0.2em; text-transform: uppercase;
    color: var(--muted); margin-bottom: 14px;
  }
  .bal {
    display: grid;
    grid-template-columns: 110px 1fr 100px;
    gap: 14px;
    padding: 9px 0;
    align-items: center;
    font-size: 13px;
  }
  .bal .name {
    color: var(--ink);
    font-family: 'Geist', sans-serif;
    font-weight: 600;
    letter-spacing: -0.01em;
  }
  .bal .bar { position: relative; height: 12px; background: var(--paper-2); border-radius: 999px; overflow: visible; }
  .bal .bar .fill { position: absolute; top: 0; bottom: 0; border-radius: 999px; }
  .bal .bar .axis { position: absolute; top: -3px; bottom: -3px; left: 50%; width: 1.5px; background: var(--ink); }
  .bal .bar .fill.pos { left: 50%; background: var(--green); }
  .bal .bar .fill.neg { right: 50%; background: var(--debit); }
  .bal .amt {
    text-align: right;
    font-family: 'Geist', sans-serif;
    font-weight: 700;
    font-variant-numeric: tabular-nums lining-nums;
    letter-spacing: -0.01em;
  }
  .bal .amt.pos { color: var(--green-deep); }
  .bal .amt.neg { color: var(--debit-deep); }

  /* JOURNAL (log) */
  .journal { display: flex; flex-direction: column; }
  .entry {
    display: grid;
    grid-template-columns: 92px 1fr auto;
    gap: 14px;
    padding: 13px 0;
    border-bottom: 1px solid var(--rule);
    align-items: baseline;
  }
  .entry.fresh { animation: enter 0.45s ease both, flash 1.8s ease-out 0.2s; }
  .entry .when {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    color: var(--muted);
    line-height: 1.4;
    letter-spacing: 0.05em;
  }
  .entry .when .time { color: var(--ink-2); font-weight: 500; }
  .entry .what {
    font-family: 'Geist', sans-serif;
    font-size: 14px;
    color: var(--ink);
    font-weight: 500;
    letter-spacing: -0.005em;
  }
  .entry .what .id {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    color: var(--muted);
    margin-right: 7px;
    font-weight: 400;
  }
  .entry .what .arrow { color: var(--green-deep); margin: 0 5px; }
  .entry .what .note {
    color: var(--muted);
    font-family: 'Source Serif 4', serif;
    font-style: italic;
    font-weight: 400;
  }
  .entry .what .amt {
    font-family: 'Geist', sans-serif;
    font-size: 13px;
    font-weight: 700;
    color: var(--ink);
    margin-left: 7px;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.01em;
  }
  .entry.voided .what { color: var(--void); text-decoration: line-through; text-decoration-thickness: 1px; }
  .stamp {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    padding: 4px 9px;
    border: 1.5px solid currentColor;
    border-radius: 999px;
    line-height: 1;
    align-self: center;
    font-weight: 500;
  }
  .stamp.posted { color: var(--green-deep); }
  .stamp.voided { color: var(--debit-deep); border-style: dashed; }

  .empty {
    padding: 36px 0;
    color: var(--muted);
    font-family: 'Source Serif 4', serif;
    font-style: italic;
    font-size: 17px;
    text-align: center;
  }

  footer {
    margin-top: 48px;
    padding-top: 18px;
    border-top: 1.5px solid var(--ink);
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.18em;
    color: var(--muted);
    display: flex; justify-content: space-between;
  }
  footer .green { color: var(--green-deep); }

  @media (max-width: 1100px) {
    .brand .logo { font-size: 64px; }
    .tagline { font-size: 18px; }
    main { grid-template-columns: 1fr; }
    section.col { border-right: 0; border-bottom: 1px solid var(--rule); padding: 22px 0; }
    .stats { grid-template-columns: 1fr 1fr; }
    .stat { border-right: 0; border-bottom: 1px solid var(--rule); padding: 18px 0; }
    .masthead { grid-template-columns: 1fr; }
    .controls { align-items: flex-start; }
  }
</style>
</head>
<body>
<div class="topbar"></div>
<div class="wrap">

  <header class="masthead">
    <div>
      <div class="kicker">
        <span id="meta-date">—</span>
        <span class="sep">·</span>
        <span>Live ledger</span>
        <span class="sep">·</span>
        <span>EUR</span>
      </div>
      <div class="brand">
        <div class="logo">potbot<span class="dot"></span></div>
      </div>
      <div class="tagline">
        The <em>silent servant</em> in your group chat. Drops receipts,
        splits bills, stays quiet.
      </div>
    </div>
    <div class="controls">
      <span class="pill live"><span class="live-dot"></span><span id="updated">connecting…</span></span>
      <div class="pill select-wrap"><select id="chat"></select></div>
    </div>
  </header>

  <div class="stats" id="stats"></div>

  <main>
    <section class="col">
      <div class="col-head">
        <h2>Ledger<span class="accent">.</span></h2>
        <span class="count" id="count-expenses"></span>
      </div>
      <div id="col-expenses" class="ledger"></div>
    </section>
    <section class="col">
      <div class="col-head">
        <h2>Vyúčtovanie<span class="accent">.</span></h2>
        <span class="count" id="count-settle"></span>
      </div>
      <div id="col-settle"></div>
    </section>
    <section class="col">
      <div class="col-head">
        <h2>Journal<span class="accent">.</span></h2>
        <span class="count" id="count-log"></span>
      </div>
      <div id="col-log" class="journal"></div>
    </section>
  </main>

  <footer>
    <span>potbot <span class="green">·</span> whatsapp expense scribe</span>
    <span id="chat-meta">—</span>
  </footer>
</div>

<script>
const $ = (id) => document.getElementById(id);
let chats = [];
let seenExpenseIds = new Set();
let seenLogIds = new Set();
let firstRender = true;

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}
function fmtAmt(eur) {
  const n = Number(eur).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${n}<span class="ccy">EUR</span>`;
}
function fmtAmtPlain(eur) {
  return Number(eur).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtWhen(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const date = d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' }).toUpperCase();
  const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return `<div>${date}</div><div class="time">${time}</div>`;
}
function todayMast() {
  return new Date().toLocaleDateString('en-GB', {
    weekday: 'long', day: '2-digit', month: 'long', year: 'numeric'
  }).toUpperCase();
}

function renderStats(s) {
  const total = s.expenses.reduce((a, r) => a + r.amount, 0);
  const parties = new Set();
  s.expenses.forEach(r => { parties.add(r.payer); parties.add(r.ower); });
  const settleSum = s.transfers.reduce((a, t) => a + t.amount, 0);
  const settleCount = s.transfers.length;
  $('stats').innerHTML = `
    <div class="stat">
      <div class="label">Total on the books</div>
      <div class="value">${fmtAmtPlain(total)}<span class="unit">EUR active</span></div>
      <div class="sub">across ${s.expenses.length} entr${s.expenses.length === 1 ? 'y' : 'ies'}</div>
    </div>
    <div class="stat">
      <div class="label">To settle</div>
      <div class="value">${fmtAmtPlain(settleSum)}<span class="unit">EUR</span></div>
      <div class="sub">in ${settleCount} transfer${settleCount === 1 ? '' : 's'}</div>
    </div>
    <div class="stat">
      <div class="label">Parties</div>
      <div class="value">${parties.size}</div>
      <div class="sub">on the roster</div>
    </div>
    <div class="stat">
      <div class="label">Logged today</div>
      <div class="value">${countToday(s.log)}</div>
      <div class="sub">events past midnight</div>
    </div>`;
}

function countToday(log) {
  const today = new Date(); today.setHours(0,0,0,0);
  return log.filter(r => { const d = new Date(r.when); return !isNaN(d) && d >= today; }).length;
}

function renderExpenses(rows) {
  $('count-expenses').textContent = rows.length ? `${rows.length} active` : '—';
  if (!rows.length) return $('col-expenses').innerHTML = '<div class="empty">The pot is empty. Nothing owed, nothing owing.</div>';
  let html = '';
  rows.forEach((r) => {
    const fresh = !firstRender && !seenExpenseIds.has(r.id) ? ' fresh' : '';
    html += `<div class="row${fresh}">
      <div class="id">№${r.id}</div>
      <div class="body">
        <div class="who">${escapeHtml(r.payer)}<span class="arrow">→</span>${escapeHtml(r.ower)}</div>
        ${r.note ? `<div class="note">${escapeHtml(r.note)}</div>` : ''}
      </div>
      <div class="amt">${fmtAmt(r.amount)}</div>
    </div>`;
  });
  $('col-expenses').innerHTML = html;
}

function renderSettle(transfers, balances) {
  $('count-settle').textContent = transfers.length ? `${transfers.length} transfer${transfers.length === 1 ? '' : 's'}` : 'all square';
  let html = '';
  if (!transfers.length) {
    html += '<div class="empty">All square. Nobody owes a thing.</div>';
  } else {
    transfers.forEach((t) => {
      html += `<div class="transfer">
        <div class="who from"><span class="role">debtor</span>${escapeHtml(t.from)}</div>
        <div class="arrow-col">
          <div class="pay">${fmtAmt(t.amount)}</div>
          <div class="arrow"></div>
        </div>
        <div class="who to"><span class="role">creditor</span>${escapeHtml(t.to)}</div>
      </div>`;
    });
  }
  if (balances.length) {
    const max = Math.max(1, ...balances.map(b => Math.abs(b.amount)));
    html += '<div class="balances"><div class="label">Net balances</div>';
    balances.forEach(b => {
      const pct = (Math.abs(b.amount) / max) * 50;
      const cls = b.amount > 0 ? 'pos' : 'neg';
      const fill = b.amount > 0
        ? `<div class="fill pos" style="width:${pct}%"></div>`
        : `<div class="fill neg" style="width:${pct}%"></div>`;
      const sign = b.amount > 0 ? '+' : '−';
      html += `<div class="bal">
        <div class="name">${escapeHtml(b.name)}</div>
        <div class="bar"><div class="axis"></div>${fill}</div>
        <div class="amt ${cls}">${sign}${fmtAmtPlain(Math.abs(b.amount))}</div>
      </div>`;
    });
    html += '</div>';
  }
  $('col-settle').innerHTML = html;
}

function renderLog(rows) {
  $('count-log').textContent = rows.length ? `${rows.length} entr${rows.length === 1 ? 'y' : 'ies'}` : '—';
  if (!rows.length) return $('col-log').innerHTML = '<div class="empty">No activity yet — the journal is fresh.</div>';
  let html = '';
  rows.forEach((r) => {
    const fresh = !firstRender && !seenLogIds.has(r.id) ? ' fresh' : '';
    const cls = r.voided ? `entry voided${fresh}` : `entry${fresh}`;
    const stamp = r.voided
      ? `<span class="stamp voided">Voided</span>`
      : `<span class="stamp posted">Posted</span>`;
    const note = r.note ? ` <span class="note">— ${escapeHtml(r.note)}</span>` : '';
    html += `<div class="${cls}">
      <div class="when">${fmtWhen(r.when)}</div>
      <div class="what">
        <span class="id">№${r.id}</span>${escapeHtml(r.payer)}<span class="arrow">→</span>${escapeHtml(r.ower)}
        <span class="amt">${fmtAmtPlain(r.amount)}</span>${note}
      </div>
      ${stamp}
    </div>`;
    if (r.voided && r.voided_reason) {
      html += `<div class="entry voided">
        <div class="when">${fmtWhen(r.voided_at)}</div>
        <div class="what" style="color:var(--muted);text-decoration:none">↳ reason: <em>${escapeHtml(r.voided_reason)}</em></div>
        <span class="stamp voided">Reason</span>
      </div>`;
    }
  });
  $('col-log').innerHTML = html;
}

async function refresh() {
  const chatId = $('chat').value;
  if (!chatId) return;
  const r = await fetch(`/api/state?chat_id=${encodeURIComponent(chatId)}`);
  if (!r.ok) return;
  const s = await r.json();
  renderStats(s);
  renderExpenses(s.expenses);
  renderSettle(s.transfers, s.balances);
  renderLog(s.log);

  // Track which IDs we've seen so we can highlight new ones next refresh.
  seenExpenseIds = new Set(s.expenses.map(e => e.id));
  seenLogIds = new Set(s.log.map(e => e.id));
  firstRender = false;

  $('updated').textContent = "live · " + new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  $('chat-meta').textContent = `Chat: ${chatId}`;
}

async function loadChats() {
  const r = await fetch('/api/chats');
  const next = await r.json();
  const sel = $('chat');
  const prev = sel.value;
  const sameKeys = next.length === chats.length
    && next.every((c, i) => c.chat_jid === chats[i]?.chat_jid);
  if (!sameKeys) {
    sel.innerHTML = '';
    for (const c of next) {
      const opt = document.createElement('option');
      opt.value = c.chat_jid; opt.textContent = `${c.chat_jid}  ·  ${c.count}`;
      sel.appendChild(opt);
    }
    if (prev && next.some(c => c.chat_jid === prev)) sel.value = prev;
  }
  chats = next;
  if (!chats.length) {
    $('col-expenses').innerHTML = '<div class="empty">No chats in the ledger yet — let the bot record one, or insert a row directly.</div>';
    $('col-settle').innerHTML = '';
    $('col-log').innerHTML = '';
    $('stats').innerHTML = '';
    $('updated').textContent = "no data";
    $('chat-meta').textContent = '—';
  }
}

async function tick() {
  await loadChats();
  if (chats.length) await refresh();
}

$('chat').addEventListener('change', () => { firstRender = true; refresh(); });
$('meta-date').textContent = todayMast();
tick();
setInterval(tick, 1000);
</script>
</body>
</html>
"""


def _name(jid: str) -> str:
    return jid.split("@", 1)[0]


def _settle(net_cents: dict[str, int]) -> list[dict]:
    creditors: list[tuple[int, str]] = []
    debtors: list[tuple[int, str]] = []
    for jid, c in net_cents.items():
        if c > 0:
            heappush(creditors, (-c, jid))
        elif c < 0:
            heappush(debtors, (c, jid))
    out: list[dict] = []
    while creditors and debtors:
        cred_neg, cred_jid = heappop(creditors)
        deb_pos, deb_jid = heappop(debtors)
        cred = -cred_neg
        deb = -deb_pos
        pay = min(cred, deb)
        out.append({"from": _name(deb_jid), "to": _name(cred_jid), "amount": pay / 100.0})
        if cred > pay:
            heappush(creditors, (-(cred - pay), cred_jid))
        if deb > pay:
            heappush(debtors, (-(deb - pay), deb_jid))
    return out


@app.get("/")
def index():
    return INDEX_HTML


@app.get("/api/chats")
def api_chats():
    rows = connect().execute(
        "SELECT chat_jid, COUNT(*) AS n FROM expenses GROUP BY chat_jid ORDER BY MAX(id) DESC"
    ).fetchall()
    return jsonify([{"chat_jid": r["chat_jid"], "count": r["n"]} for r in rows])


@app.get("/api/state")
def api_state():
    chat_id = request.args.get("chat_id", "").strip()
    if not chat_id:
        return jsonify({"expenses": [], "transfers": [], "balances": [], "log": []})

    db = connect()
    active = db.execute(
        "SELECT * FROM expenses WHERE chat_jid=? AND voided_at IS NULL ORDER BY id DESC",
        (chat_id,),
    ).fetchall()
    all_rows = db.execute(
        "SELECT * FROM expenses WHERE chat_jid=? ORDER BY id DESC LIMIT 100",
        (chat_id,),
    ).fetchall()

    expenses = [
        {
            "id": r["id"],
            "payer": _name(r["payer_jid"]),
            "ower": _name(r["ower_jid"]),
            "amount": r["amount_cents"] / 100.0,
            "note": r["note"],
        }
        for r in active
    ]

    net: dict[str, int] = defaultdict(int)
    for r in active:
        net[r["payer_jid"]] += r["amount_cents"]
        net[r["ower_jid"]] -= r["amount_cents"]
    balances = [
        {"name": _name(jid), "amount": cents / 100.0}
        for jid, cents in sorted(net.items(), key=lambda kv: -kv[1])
        if cents != 0
    ]
    transfers = _settle(dict(net))

    log_rows = [
        {
            "id": r["id"],
            "when": r["created_at"],
            "payer": _name(r["payer_jid"]),
            "ower": _name(r["ower_jid"]),
            "amount": r["amount_cents"] / 100.0,
            "note": r["note"],
            "voided": r["voided_at"] is not None,
            "voided_at": r["voided_at"],
            "voided_reason": r["voided_reason"],
        }
        for r in all_rows
    ]

    return jsonify({
        "expenses": expenses,
        "transfers": transfers,
        "balances": balances,
        "log": log_rows,
    })


def main() -> None:
    parser = argparse.ArgumentParser(description="potbot dummy dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5005)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
