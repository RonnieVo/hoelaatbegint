// Reservestarter voor GitHub-crons (die vielen 2-6 dec urenlang uit of liepen uren achter).
// Cloudflare start elke 15 minuten update.yml, en tussen 07:00 en 07:50 NL ook daily-post.yml
// (die post zelf nooit dubbel). Token: GH_TOKEN = fine-grained PAT, alleen Actions read/write op deze repo.
const REPO = "RonnieVo/hoelaatbegint";

async function dispatch(env, wf, inputs) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${wf}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "hoelaatbegint-cron",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify(inputs ? { ref: "main", inputs } : { ref: "main" }),
  });
  return `${wf}: ${r.status}`;
}

function nl(d) {
  const p = new Intl.DateTimeFormat("nl-NL", { timeZone: "Europe/Amsterdam", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(d);
  return { h: +p.find((x) => x.type === "hour").value, m: +p.find((x) => x.type === "minute").value };
}

async function run(env, when) {
  if (!env.GH_TOKEN) return "geen GH_TOKEN";
  const out = [await dispatch(env, "update.yml")];
  const { h, m } = nl(when);
  if (h === 7 && m < 50) out.push(await dispatch(env, "daily-post.yml", { mode: "daily" }));
  return out.join(", ");
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(run(env, new Date(event.scheduledTime)).then((r) => console.log(r)));
  },
  async fetch() {
    return new Response("hoelaatbegint cron: ok", { headers: { "content-type": "text/plain" } });
  },
};
