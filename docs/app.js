"use strict";

const $ = (id) => document.getElementById(id);
let EVENTS = [];

function tz() {
  const v = $("tz").value;
  return v === "local" ? undefined : v;
}

function fmt(iso, opts) {
  return new Intl.DateTimeFormat("zh-Hans", {
    timeZone: tz(),
    hour12: false,
    ...opts,
  }).format(new Date(iso));
}

function fmtTime(iso) {
  return fmt(iso, { hour: "2-digit", minute: "2-digit" });
}

function fmtDay(iso) {
  return fmt(iso, { month: "short", day: "numeric", weekday: "short" });
}

function pad(n) {
  return String(n).padStart(2, "0");
}

function countdownText(ms) {
  if (ms < 0) ms = 0;
  const s = Math.floor(ms / 1000);
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  return (d > 0 ? d + "天 " : "") + pad(h) + ":" + pad(m) + ":" + pad(sec);
}

function renderStatus(now) {
  const box = $("status");
  let level = "clear";
  let active = null;
  for (const e of EVENTS) {
    const a = Date.parse(e.avoid_window.start_utc);
    const b = Date.parse(e.avoid_window.end_utc);
    if (a <= now && now <= b) {
      level = "avoid";
      active = e;
      if (e.ftmo_window) {
        const fa = Date.parse(e.ftmo_window.start_utc);
        const fb = Date.parse(e.ftmo_window.end_utc);
        if (fa <= now && now <= fb) level = "ftmo";
      }
      break;
    }
  }
  const next = EVENTS.find((e) => Date.parse(e.avoid_window.end_utc) >= now);
  box.className = "status " + level;
  if (level === "ftmo") {
    $("status-level").textContent = "🔴 FTMO 禁交易窗口进行中";
    $("countdown").textContent = countdownText(
      Date.parse(active.ftmo_window.end_utc) - now
    );
    $("status-detail").textContent =
      active.name_zh + " · 窗口 " + fmtTime(active.ftmo_window.start_utc) +
      "–" + fmtTime(active.ftmo_window.end_utc) + "，不要开仓/平仓/挂单。";
  } else if (level === "avoid") {
    $("status-level").textContent = "🟡 别开新仓窗口进行中";
    $("countdown").textContent = countdownText(
      Date.parse(active.avoid_window.end_utc) - now
    );
    $("status-detail").textContent =
      active.name_zh + " " + fmtTime(active.start_utc) + " 公布 · 避开到 " +
      fmtTime(active.avoid_window.end_utc) + "。";
  } else if (next) {
    $("status-level").textContent = "🟢 现在不在任何窗口内";
    $("countdown").textContent = countdownText(
      Date.parse(next.avoid_window.start_utc) - now
    );
    $("status-detail").textContent =
      "下一个窗口：" + next.name_zh + " · " + fmtDay(next.start_utc) + " " +
      fmtTime(next.start_utc) + " 公布，别开仓窗口 " +
      fmtTime(next.avoid_window.start_utc) + "–" +
      fmtTime(next.avoid_window.end_utc) + "。";
  } else {
    $("status-level").textContent = "🟢 日程内没有更多事件";
    $("countdown").textContent = "--:--:--";
    $("status-detail").textContent = "请更新 data/schedule.json。";
  }
}

function renderEvents(now) {
  const horizon = now + 14 * 86400 * 1000;
  const list = EVENTS.filter(
    (e) =>
      Date.parse(e.avoid_window.end_utc) >= now &&
      Date.parse(e.start_utc) <= horizon
  );
  if (!list.length) {
    $("events").innerHTML = '<p class="muted">未来 14 天没有已排期的大事件。</p>';
    return;
  }
  let html = "";
  let lastDay = "";
  for (const e of list) {
    const day = fmtDay(e.start_utc);
    if (day !== lastDay) {
      html += '<div class="day">' + day + "</div>";
      lastDay = day;
    }
    const stars = "★".repeat(e.stars) + "☆".repeat(5 - e.stars);
    const ftmo = e.ftmo_restricted
      ? '<span class="tag ftmo">FTMO ±2分钟</span>'
      : "";
    html +=
      '<article class="event"><div class="top">' +
      '<span class="name">' + e.name_zh + ftmo + "</span>" +
      '<span class="time">' + fmtTime(e.start_utc) + "</span></div>" +
      '<div class="small muted">' + e.name_en + " · " + e.agency +
      (e.period ? " · " + e.period : "") +
      ' · <span class="stars">' + stars + "</span></div>" +
      '<div class="small"><span class="tag avoid">别开仓 ' +
      fmtTime(e.avoid_window.start_utc) + "–" +
      fmtTime(e.avoid_window.end_utc) + "</span></div>" +
      '<div class="guide">📖 ' + e.guide_zh + "</div></article>";
  }
  $("events").innerHTML = html;
}

function tick() {
  const now = Date.now();
  renderStatus(now);
  renderEvents(now);
}

fetch("events.json")
  .then((r) => {
    if (!r.ok) throw new Error("events.json " + r.status);
    return r.json();
  })
  .then((data) => {
    EVENTS = data.events;
    tick();
    setInterval(tick, 1000);
  })
  .catch((err) => {
    $("status-level").textContent = "数据加载失败";
    $("status-detail").textContent = String(err);
  });

$("tz").addEventListener("change", tick);
