import React, { useEffect, useState } from "react";
import { api, BASE } from "./lib/api.js";

const money = (v) => `$${Number(v || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
const timeAgo = (iso) => {
  if (!iso) return "never active yet";
  const mins = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "active just now";
  if (mins < 60) return `active ${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `active ${hrs} hr ago`;
  return `active ${Math.floor(hrs / 24)} day ago`;
};
const Presence = ({ person }) => person?.is_online
  ? <span className="online">● Online now</span>
  : <span className="muted">○ {timeAgo(person?.last_seen)}</span>;
const initials = (name = "?") => name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
const STATUS_LABEL = {
  OPEN: "Open", INVITED: "Invitations sent", ACTIVE: "Active", IN_REVIEW: "In review",
  REVISION: "Revision requested", COMPLETED: "Completed", CANCELLED: "Cancelled",
  PENDING: "Pending", ACCEPTED: "Accepted", REJECTED: "Rejected", REVOKED: "Filled by another",
};

/* In-app modal replacing browser prompt/confirm/alert. */
export function askModal({ title, label = "", initial = "", type = "text",
                           confirmText = "Send", danger = false }) {
  return new Promise((resolve) => {
    window.dispatchEvent(new CustomEvent("flexflow-ask", {
      detail: { title, label, initial, type, confirmText, danger, resolve } }));
  });
}
const askText = (title, initial = "") => askModal({ title, initial });

function Avatar({ name, size = 44 }) {
  return <div className="avatar" style={{ width: size, height: size, fontSize: size * 0.36 }}>{initials(name)}</div>;
}

function Stars({ value }) {
  return <span className="stars" title={`${value}/5`}>{"★".repeat(Math.round(value))}<span className="stars-dim">{"★".repeat(5 - Math.round(value))}</span></span>;
}

export default function App() {
  const [user, setUser] = useState(() => JSON.parse(localStorage.getItem("flexflow_user") || "null"));
  const [page, setPage] = useState(user ? "dashboard" : "home");
  const [toast, setToast] = useState("");
  const [ask, setAsk] = useState(null);
  const [askValue, setAskValue] = useState("");
  const [loading, setLoading] = useState(false);
  const [slowLoading, setSlowLoading] = useState(false);
  useEffect(() => {
    let showTimer, slowTimer;
    const onLoading = (e) => {
      if (e.detail > 0) {
        clearTimeout(showTimer); clearTimeout(slowTimer);
        showTimer = setTimeout(() => setLoading(true), 700);
        slowTimer = setTimeout(() => setSlowLoading(true), 4000);
      } else {
        clearTimeout(showTimer); clearTimeout(slowTimer);
        setLoading(false); setSlowLoading(false);
      }
    };
    window.addEventListener("flexflow-loading", onLoading);
    return () => window.removeEventListener("flexflow-loading", onLoading);
  }, []);
  const loadingPopup = loading && (
    <div className="loading-overlay" role="status" aria-live="polite">
      <div className="loading-card">
        <div className="loading-spinner" aria-hidden="true"></div>
        <h2>{slowLoading ? "The server is waking up" : "Loading FlexFlow"}</h2>
        <p>{slowLoading
          ? "Because this demo uses free hosting, the server sleeps when nobody visits, so the first load takes a little longer, up to a minute. Then everything becomes fast. Please wait a little, it has not stopped."
          : "Please wait a moment."}</p>
        <p className="loading-bn">Free hosting ব্যবহার করা হয়েছে বলে প্রথমবার খুলতে একটু বেশি সময় লাগছে। একটু অপেক্ষা করো, server জাগলেই সব fast হয়ে যাবে।</p>
      </div>
    </div>
  );
  useEffect(() => {
    const onAsk = (e) => { setAsk(e.detail); setAskValue(e.detail.initial || ""); };
    window.addEventListener("flexflow-ask", onAsk);
    return () => window.removeEventListener("flexflow-ask", onAsk);
  }, []);
  const closeAsk = (value) => { ask?.resolve(value); setAsk(null); };
  const [workspaceId, setWorkspaceId] = useState(null);
  const [editingJob, setEditingJob] = useState(null);

  const [dark, setDark] = useState(localStorage.getItem("flexflow_dark") === "1");
  const [tour, setTour] = useState(false);
  useEffect(() => {
    document.body.classList.toggle("dark", dark);
    localStorage.setItem("flexflow_dark", dark ? "1" : "0");
  }, [dark]);
  const showToast = (msg) => { setToast(msg); setTimeout(() => setToast(""), 4200); };
  const [history, setHistory] = useState([]);
  const go = (p, id) => {
    if (id) setWorkspaceId(id);
    setPage((current) => {
      if (current !== p) setHistory((h) => [...h.slice(-19), current]);
      return p;
    });
    window.scrollTo(0, 0);
  };
  const goBack = (fallback = "dashboard") => {
    setHistory((h) => {
      const prev = h[h.length - 1];
      setPage(prev || fallback);
      return h.slice(0, -1);
    });
    window.scrollTo(0, 0);
  };

  const onAuth = (data) => {
    localStorage.setItem("flexflow_token", data.token);
    localStorage.setItem("flexflow_user", JSON.stringify(data.user));
    setUser(data.user);
    if (!localStorage.getItem("flexflow_tour_done")) setTour(true);
    go("dashboard");
    showToast(`Welcome, ${data.user.name}`);
  };
  useEffect(() => {
    const onExpired = () => { setUser(null); go("auth");
      showToast("Session expired. Please sign in again."); };
    window.addEventListener("flexflow-session-expired", onExpired);
    return () => window.removeEventListener("flexflow-session-expired", onExpired);
  }, []);
  const logout = () => {
    localStorage.removeItem("flexflow_token");
    localStorage.removeItem("flexflow_user");
    setUser(null); go("home");
  };

  if (!user || page === "home") {
    return (
      <div>
        {ask && (
        <div className="modal-backdrop" onClick={() => closeAsk(null)}>
          <div className="modal ask-modal" onClick={(e) => e.stopPropagation()}>
            <h2>{ask.title}</h2>
            {ask.label && <p className="muted">{ask.label}</p>}
            {ask.type === "confirm" ? null : ask.type === "datetime" ? (
              <input type="datetime-local" value={askValue} autoFocus
                onChange={(e) => setAskValue(e.target.value)} />
            ) : (
              <textarea rows="4" value={askValue} autoFocus
                onChange={(e) => setAskValue(e.target.value)} />
            )}
            <div className="row">
              <button className="btn outline" onClick={() => closeAsk(null)}>Cancel</button>
              <button className={`btn ${ask.danger ? "danger" : "primary"}`}
                onClick={() => closeAsk(ask.type === "confirm" ? true : askValue)}>
                {ask.confirmText}</button>
            </div>
          </div>
        </div>
      )}
      {toast && <div className="toast">{toast}</div>}
      {loadingPopup}
        {page === "auth" && !user
          ? <AuthPage onAuth={onAuth} go={go} showToast={showToast} />
          : <Landing go={go} user={user} showToast={showToast} dark={dark} setDark={setDark} />}
      </div>
    );
  }

  return (
    <div className="shell">
      {ask && (
        <div className="modal-backdrop" onClick={() => closeAsk(null)}>
          <div className="modal ask-modal" onClick={(e) => e.stopPropagation()}>
            <h2>{ask.title}</h2>
            {ask.label && <p className="muted">{ask.label}</p>}
            {ask.type === "confirm" ? null : ask.type === "datetime" ? (
              <input type="datetime-local" value={askValue} autoFocus
                onChange={(e) => setAskValue(e.target.value)} />
            ) : (
              <textarea rows="4" value={askValue} autoFocus
                onChange={(e) => setAskValue(e.target.value)} />
            )}
            <div className="row">
              <button className="btn outline" onClick={() => closeAsk(null)}>Cancel</button>
              <button className={`btn ${ask.danger ? "danger" : "primary"}`}
                onClick={() => closeAsk(ask.type === "confirm" ? true : askValue)}>
                {ask.confirmText}</button>
            </div>
          </div>
        </div>
      )}
      {toast && <div className="toast">{toast}</div>}
      {loadingPopup}
      <Sidebar user={user} page={page} go={go} logout={logout} />
      {tour && <OnboardingTour user={user} close={() => { setTour(false); localStorage.setItem("flexflow_tour_done", "1"); }} go={go} />}
      <main className="main">
        <Topbar user={user} go={go} goBack={goBack} dark={dark} setDark={setDark} showToast={showToast} />
        {page === "dashboard" && <Dashboard user={user} go={go} />}
        {page === "post" && user.role === "CLIENT" && <PostJob go={go} goBack={goBack} showToast={showToast} editing={editingJob} clearEditing={() => setEditingJob(null)} />}
        {page === "jobs" && <Jobs user={user} go={go} />}
        {page === "opportunities" && <Opportunities go={go} showToast={showToast} />}
        {page === "talent" && <Talent showToast={showToast} />}
        {page === "browse" && <BrowseJobs go={go} showToast={showToast} />}
        {page === "services" && <Services user={user} go={go} showToast={showToast} />}
        {page === "workspace" && <Workspace jobId={workspaceId} user={user} go={go} goBack={goBack} showToast={showToast} onEdit={(j) => { setEditingJob(j); go("post"); }} />}
        {page === "messages" && <Messages user={user} showToast={showToast} />}
        {page === "profile" && <Profile user={user} setUser={(u) => { setUser(u); localStorage.setItem("flexflow_user", JSON.stringify(u)); }} showToast={showToast} />}
        {page === "wallet" && <Wallet user={user} showToast={showToast} />}
      </main>
    </div>
  );
}

function OnboardingTour({ user, close, go }) {
  const [step, setStep] = useState(0);
  const steps = user.role === "CLIENT" ? [
    ["Welcome to FlexFlow", "Post a job in plain words. AI refines it into a professional brief."],
    ["Review your shortlist", "Freelancers are shown with easy match scores, and newcomers get a fair chance."],
    ["Safe contracts", "Your money is kept safe and is paid only when you approve the work."],
  ] : [
    ["Welcome to FlexFlow", "No bidding wars. Matched jobs invite you directly."],
    ["Browse and reach out", "See open jobs with your match %, message clients, express interest."],
    ["Grow your profile", "Portfolio, verified skill badges and reviews raise your match quality."],
  ];
  const last = step === steps.length - 1;
  return (
    <div className="modal-backdrop">
      <div className="modal tour">
        <div className="pill dark-pill">Step {step + 1} of {steps.length}</div>
        <h2>{steps[step][0]}</h2><p className="modal-bio">{steps[step][1]}</p>
        <div className="row">
          <button className="btn ghost" onClick={close}>Skip tour</button>
          <button className="btn primary" onClick={() => last ? close() : setStep(step + 1)}>
            {last ? "Start exploring" : "Next"}</button>
        </div>
      </div>
    </div>
  );
}

/* --------------------------------------------------------------- landing */
const CATEGORY_ICONS = { "Web Development": "⌘", "Mobile App": "▣", "UI/UX Design": "◎",
  "Data & AI": "✦", "Writing": "✎", "Marketing": "➤", "Video & Animation": "▶" };
const POPULAR_SERVICES = [
  ["Website development", "React, Django, WordPress sites that load fast", "from $150"],
  ["Mobile app development", "Flutter apps for Android and iOS", "from $300"],
  ["Logo & brand design", "Clean identities and UI kits in Figma", "from $60"],
  ["Data analysis & ML", "Dashboards, models and clear insights", "from $120"],
  ["SEO & content writing", "Articles that rank and read well", "from $40"],
  ["Video editing", "Shorts, reels and product videos", "from $50"],
];

function Counter({ value }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    let n = 0; const target = Number(value) || 0;
    const step = Math.max(1, Math.ceil(target / 30));
    const t = setInterval(() => { n += step; if (n >= target) { setShown(target); clearInterval(t); } else setShown(n); }, 40);
    return () => clearInterval(t);
  }, [value]);
  return <>{shown}</>;
}

function Landing({ go, user, showToast, dark, setDark }) {
  const [stats, setStats] = useState(null);
  const [search, setSearch] = useState("");
  const [showGuide, setShowGuide] = useState(false);
  useEffect(() => { api("/stats/").then(setStats).catch(() => {}); }, []);
  const start = () => go(user ? "dashboard" : "auth");
  const contactClient = async (job) => {
    if (!user) return go("auth");
    const content = await askText(`Message to ${job.client_name} about "${job.title}"`);
    if (!content) return;
    try { await api("/messages/", { method: "POST", body: { recipient: job.client, content } });
      showToast && showToast("Message sent to the client."); }
    catch (e) { showToast && showToast(e.message); }
  };
  const expressInterest = async (job) => {
    if (!user) return go("auth");
    if (user.role !== "FREELANCER") { showToast && showToast("Only freelancers can express interest."); return; }
    let draft = "";
    try { draft = (await api(`/jobs/${job.id}/pitch/`, { method: "POST" })).pitch; } catch {}
    const message = await askText(`Why are you right for "${job.title}"?`, draft);
    if (!message) return;
    try { await api(`/jobs/${job.id}/interest/`, { method: "POST", body: { message } });
      showToast && showToast("Interest sent. The client has been notified."); }
    catch (e) { showToast && showToast(e.message); }
  };
  return (
    <div className="landing">
      <header className="nav">
        <button className="logo logo-btn" onClick={() => go("home")} title="FlexFlow home">flex<span>flow</span></button>
        <nav className="nav-links">
          <a href="#categories">Categories</a><a href="#jobs">Open jobs</a><a href="#talent">Top talent</a><a href="#how">How it works</a><a href="#fair">Fair matching</a><button className="nav-guide-btn" onClick={() => setShowGuide(true)}>User guide</button>
        </nav>
        <div className="nav-actions">
          <button className="icon-btn theme-btn" title="Toggle dark mode"
            onClick={() => setDark(!dark)}>{dark ? "☀ Light" : "◐ Dark"}</button>
          {user
            ? <button className="btn primary" onClick={() => go("dashboard")}>Open dashboard</button>
            : <><button className="btn ghost" onClick={() => go("auth")}>Sign in</button>
              <button className="btn primary" onClick={() => go("auth")}>Get started</button></>}
        </div>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <div className="pill">The future of freelancing is here</div>
          <h1>Work without <span className="grad">boundaries.</span></h1>
          <p>FlexFlow replaces bidding wars with intelligent matching. Describe your job in a few
            words, AI refines it into a clear brief, and the best matched freelancers get an
            exclusive invitation. First to accept starts the contract.</p>
          <form className="hero-search" onSubmit={(e) => { e.preventDefault(); start(); }}>
            <input value={search} onChange={(e) => setSearch(e.target.value)}
              placeholder="Try &quot;React developer&quot; or &quot;logo design&quot;" />
            <button className="btn primary" type="submit">Search</button>
          </form>
          <div className="hero-popular"><span>Popular:</span>
            {["React", "Flutter", "Figma", "Python", "SEO"].map((t) => (
              <button key={t} onClick={() => { setSearch(t); start(); }}>{t}</button>))}
          </div>
          <div className="hero-cta">
            <button className="btn primary big" onClick={start}>Hire talent</button>
            <button className="btn outline big" onClick={start}>Find work</button>
          </div>
          <div className="hero-points">
            <span>✓ No bidding wars</span><span>✓ Safe payments, held until work is done</span><span>✓ Newcomers get a fair chance</span>
          </div>
          {stats && (
            <div className="hero-stats">
              <div><strong><Counter value={stats.freelancers} /></strong><small>Freelancers</small></div>
              <div><strong>{stats.clients}</strong><small>Clients</small></div>
              <div><strong><Counter value={stats.open_jobs} /></strong><small>Open jobs</small></div>
              <div><strong>{stats.completed_jobs}</strong><small>Completed</small></div>
            </div>
          )}
        </div>
        <div className="hero-card">
          <div className="invite-card">
            <div className="invite-head"><span>⚡ Exclusive invite</span><span className="expiry">First to accept</span></div>
            <h3>React dashboard for an e-commerce shop</h3>
            <p>Budget $450 · Intermediate · React, JavaScript, REST API</p>
            <div className="match-row"><span>Your match</span><strong>92%</strong></div>
            <div className="match-bar"><div style={{ width: "92%" }} /></div>
            <ul className="reasons">
              <li>Matches 3 of 3 required skills</li>
              <li>Rising Talent visibility applied</li>
              <li>Budget fits your rate</li>
            </ul>
            <button className="btn primary full" onClick={start}>Accept and start contract</button>
          </div>
        </div>
      </section>

      <section id="categories" className="section">
        <h2>Browse by category</h2>
        <p className="section-sub">Whatever you are building, matched talent is one invitation away.</p>
        <div className="category-grid">
          {(stats?.categories || []).map((c) => (
            <button key={c.id} className="category-card" onClick={start}>
              <span className="category-icon">{CATEGORY_ICONS[c.name] || "✦"}</span>
              <strong>{c.name}</strong><small>Find matched talent →</small>
            </button>
          ))}
        </div>
        <h2 className="section-title center">Popular services</h2>
        <div className="grid3">
          {(stats?.services?.length ? stats.services : []).map((svc) => (
            <div key={svc.id} className="feature service-card">
              <small className="muted">{svc.category_name} · by {svc.freelancer_name} · {svc.freelancer_level}</small>
              <h3>{svc.title}</h3><p>{svc.description}</p>
              <div className="service-foot">
                <strong>from {money(Math.min(...svc.tiers.map((t) => t.price)))}</strong>
                <span className="muted">{svc.orders_count} orders</span>
                <button className="link" onClick={start}>Order →</button></div>
            </div>
          ))}
          {!stats?.services?.length && POPULAR_SERVICES.map(([title, desc, price]) => (
            <div key={title} className="feature service-card">
              <h3>{title}</h3><p>{desc}</p>
              <div className="service-foot"><strong>{price}</strong>
                <button className="link" onClick={start}>Get matched →</button></div>
            </div>
          ))}
        </div>
      </section>

      <MatchingDemo stats={stats} start={start} />

      <section id="jobs" className="section alt">
        <h2>Latest open jobs</h2>
        <p className="section-sub">Real jobs waiting for the right freelancer. See one you like?
          Message the client or express your interest directly, no bidding war needed.</p>
        <div className="list home-jobs">
          {(stats?.latest_jobs || []).map((j) => (
            <div key={j.id} className="job-row home-job">
              <div className="job-main"><strong>{j.title}</strong>
                <small>{j.category_name} · {j.experience_level} · posted by {j.client_name}</small>
                <div className="chips small">{j.skill_names.map((s) => <span key={s} className="chip">{s}</span>)}</div></div>
              <div className="job-side"><strong>{money(j.budget)}</strong>
                <div className="row">
                  <button className="btn outline" onClick={() => contactClient(j)}>Message client</button>
                  <button className="btn primary" onClick={() => expressInterest(j)}>I'm interested</button>
                </div></div>
            </div>
          ))}
          {stats && stats.latest_jobs.length === 0 &&
            <div className="card empty">No open jobs right now. Post the first one.</div>}
        </div>
      </section>

      <section id="talent" className="section">
        <h2>Top freelancers</h2>
        <p className="section-sub">Proven pros and rising talent, side by side. That is the FlexFlow way.</p>
        <div className="candidate-grid">
          {(stats?.top_freelancers || []).map((p) => (
            <div key={p.id} className="candidate">
              <div className="candidate-head"><Avatar name={p.name} />
                <div><strong>{p.name}</strong><small>{p.headline}</small></div></div>
              <div className="candidate-meta">
                <span>{p.rating ? `★ ${p.rating}` : "New"}</span><span>{money(p.hourly_rate)}/hr</span>
                <span>{p.completed_jobs} jobs done</span>
                {p.rising_talent && <span className="rising">Rising Talent</span>}</div>
              <div className="chips small">{p.skills.slice(0, 4).map((s) => <span key={s.name} className="chip">{s.name}</span>)}</div>
              <button className="btn outline full" onClick={start}>Hire {p.name.split(" ")[0]}</button>
            </div>
          ))}
        </div>
      </section>

      <section className="section alt">
        <div className="grid2">
          <div className="feature audience">
            <div className="feature-icon">▤</div><h3>For clients</h3>
            <p>Post in plain words, AI writes the brief, matched freelancers get exclusive
              invitations. Your money is kept safe until you approve the work.</p>
            <button className="btn primary" onClick={start}>Post a job</button>
          </div>
          <div className="feature audience">
            <div className="feature-icon">⚡</div><h3>For freelancers</h3>
            <p>No proposal spam. Get invited to jobs that fit your skills, or browse open jobs
              and reach out to clients yourself. Newcomers get fair visibility from day one.</p>
            <button className="btn primary" onClick={start}>Find work</button>
          </div>
        </div>
        <div className="trust-strip">
          <span>🔒 Safe payments, held until work is done</span><span>★ Verified reviews</span>
          <span>⚖ Explainable match scores</span><span>✉ Direct messaging</span>
        </div>
      </section>

      <section id="why" className="section">
        <h2>Why FlexFlow?</h2>
        <p className="section-sub">We dismantled the traditional freelance model. No endless scrolling, no proposal spam. Just work.</p>
        <div className="grid3">
          <div className="feature"><div className="feature-icon">◎</div><h3>AI refined briefs</h3>
            <p>Write a short draft. A free LLM turns it into a professional, complete job post and extracts the real skills needed.</p></div>
          <div className="feature"><div className="feature-icon">⚡</div><h3>First to accept invites</h3>
            <p>Speed matters. Matched freelancers receive an exclusive invitation. The first to accept locks the contract instantly.</p></div>
          <div className="feature"><div className="feature-icon">⚖</div><h3>Equitable opportunity</h3>
            <p>We mix top rated freelancers with new talent, so skilled newcomers are seen, not hidden.</p></div>
        </div>
      </section>

      <section id="how" className="section alt">
        <h2>Hiring made human again</h2>
        <div className="grid3">
          <div className="step"><span>01</span><h3>Post a smart job</h3><p>Draft your requirement in plain words and let AI refine it into a brief that attracts the right talent.</p></div>
          <div className="step"><span>02</span><h3>Review your shortlist</h3><p>See candidates ranked by skill, rating, budget fit and availability, each with a clear match explanation.</p></div>
          <div className="step"><span>03</span><h3>Instant contract</h3><p>Send invitations. The moment a freelancer accepts, the contract is live and the money is kept safe.</p></div>
        </div>
      </section>

      <section id="fair" className="section">
        <h2>Fair by design</h2>
        <p className="section-sub">Every match score is explainable: skill fit 45, rating 15, budget fit 15,
          availability and points 15, portfolio evidence 10. Newcomers are judged on skill and evidence,
          not punished for having no platform history.</p>
        {stats && <div className="chips">{stats.categories.map((c) => <span key={c.id} className="chip">{c.name}</span>)}</div>}
        <div className="score-bars">
          {[["Skill fit", 45], ["Rating", 15], ["Budget fit", 15], ["Availability", 15], ["Portfolio evidence", 10]].map(([label, v]) => (
            <div key={label} className="score-bar"><span>{label}</span>
              <div className="match-bar"><div style={{ width: `${v * 2}%` }} /></div><strong>{v}</strong></div>
          ))}
        </div>
      </section>

      <section className="section alt">
        <h2>Loved by both sides</h2>
        <div className="grid3">
          {[["Sarah Khan", "Client, Dhaka startup", "I wrote two lines. AI turned it into a proper brief and the shortlist was spot on. Contract started the same hour."],
            ["Arif Rahman", "Freelancer, Rising Talent", "On other platforms I never got seen as a newcomer. Here my skill put me on the shortlist and I won my first contract."],
            ["Tanvir Hasan", "Senior React developer", "No proposal spam, no bidding war. I only get invitations that actually match my skills and rate."]].map(([name, role, text]) => (
            <div key={name} className="feature quote"><p>“{text}”</p>
              <div className="candidate-head"><Avatar name={name} size={40} />
                <div><strong>{name}</strong><small>{role}</small></div></div></div>
          ))}
        </div>
      </section>

      <section className="section">
        <h2>Questions, answered</h2>
        <div className="faq">
          {[["How is this different from Upwork or Fiverr?", "There is no bidding and no gig catalogue. A client posts a job, AI refines the brief, and the best matched freelancers receive an exclusive invitation. First to accept starts the contract."],
            ["I am new. Will I ever get work?", "Yes. Rising Talent is interleaved into every shortlist, and newcomers are scored on skill and portfolio evidence, not punished for having no platform history."],
            ["How does payment stay safe?", "The money is kept safe when the work starts and is paid only when the client approves the finished work."],
            ["What does the AI actually do?", "A free LLM refines short job drafts into professional briefs and extracts required skills. Ranking itself is a transparent, explainable score, not a black box."]].map(([q, a]) => (
            <details key={q}><summary>{q}</summary><p>{a}</p></details>
          ))}
        </div>
      </section>

      <section className="cta">
        <h2>Ready to change how you work?</h2>
        <p>Join FlexFlow and experience fair matching, instant contracts and secure payments.</p>
        <button className="btn primary big" onClick={start}>{user ? "Open dashboard" : "Create free account"}</button>
      </section>


      {showGuide && (
        <div className="guide-overlay" onClick={() => setShowGuide(false)}>
          <div className="guide-modal" onClick={(e) => e.stopPropagation()}>
            <div className="guide-head">
              <h2>How to use FlexFlow</h2>
              <button className="btn ghost" onClick={() => setShowGuide(false)}>Close</button>
            </div>
            <p><strong>Just looking?</strong> Use a demo account, no sign up needed. Press <strong>Sign in</strong> and log in as <strong>client / demo12345</strong> to see the client side, or <strong>freelancer / demo12345</strong> to see the freelancer side.</p>
            <h3>If you want to hire (client)</h3>
            <ol className="guide-steps">
              <li><strong>Sign in</strong> with the demo client account above, or create your own free account.</li>
              <li>Press <strong>Post a job</strong> and write your job in a few simple words. AI will turn it into a clear brief.</li>
              <li>FlexFlow shows <strong>matched freelancers</strong> with a score you can understand. Send an invitation.</li>
              <li>The <strong>first freelancer to accept</strong> starts the contract. Money stays safe with FlexFlow until the work is done.</li>
              <li>Chat inside FlexFlow, check the delivered work, then release the payment.</li>
            </ol>
            <h3>If you want work (freelancer)</h3>
            <ol className="guide-steps">
              <li><strong>Sign in</strong> with the demo freelancer account above, or create your own free account.</li>
              <li>Complete your profile and skills so matching can find you. Newcomers also get a fair chance here.</li>
              <li>When an invitation comes, read the job and <strong>accept quickly</strong>. First to accept gets the contract.</li>
              <li>Do the work, chat with the client, and deliver from the contract page.</li>
              <li>When the client approves, the money goes to your wallet.</li>
            </ol>
            <h3>বাংলায় সহজ করে</h3>
            <ol className="guide-steps">
              <li>শুধু দেখতে চাইলে <strong>Sign in</strong> চেপে <strong>client / demo12345</strong> অথবা <strong>freelancer / demo12345</strong> দিয়ে ঢোকো।</li>
              <li><strong>Client হলে:</strong> Post a job চেপে সহজ ভাষায় কাজটা লেখো, AI সেটাকে সুন্দর brief বানিয়ে দেবে। তারপর matched freelancer-দের invitation পাঠাও।</li>
              <li><strong>Freelancer হলে:</strong> profile আর skill ঠিক করে রাখো। Invitation এলে তাড়াতাড়ি accept করো, যে আগে accept করবে কাজটা তার।</li>
              <li>টাকা FlexFlow-র কাছে নিরাপদে থাকে। কাজ শেষ করে client approve করলেই payment ছাড়া হয়।</li>
            </ol>
            <p><a className="btn primary" href="/FlexFlow-User-Guide.pdf" target="_blank" rel="noopener">Download the user guide PDF</a></p>
            <img className="guide-shot" src="/guide-landing.png" alt="Screenshot of the FlexFlow home page" />
            <p>Developed by Md. Al Mamud</p>
          </div>
        </div>
      )}
      <footer className="footer">
        <div><button className="logo light logo-btn" onClick={() => go("home")}>flex<span>flow</span></button>
          <p>The intelligent marketplace where top talent meets ambitious clients.</p></div>
        <div><h4>Platform</h4><p>Find work</p><p>Hire talent</p><p>Fair matching</p></div>
        <div><h4>Trust</h4><p>Safe payments</p><p>Easy to understand scores</p><p>Reviews</p></div>
        <div><h4>Developer</h4><p>Developed by Md. Al Mamud</p><p>&copy; 2026 Md. Al Mamud</p></div>
      </footer>
    </div>
  );
}

function MatchingDemo({ stats, start }) {
  const [picked, setPicked] = useState(["React", "JavaScript"]);
  const skills = (stats?.skills || []).slice(0, 14);
  const toggle = (skill) => setPicked(picked.includes(skill)
    ? picked.filter((s) => s !== skill) : [...picked, skill]);
  const results = (stats?.all_freelancers || []).map((p) => {
    const owned = p.skills.map((s) => s.name.toLowerCase());
    const hits = picked.filter((s) => owned.includes(s.toLowerCase())).length;
    const score = picked.length ? Math.round(100 * hits / picked.length) : 0;
    return { ...p, demo_score: score, hits };
  }).filter((p) => p.hits > 0).sort((a, b) => b.demo_score - a.demo_score).slice(0, 4);
  return (
    <section className="section">
      <h2>Try the matching, right now</h2>
      <p className="section-sub">Pick the skills your job needs and watch FlexFlow rank real
        freelancers instantly. This is exactly how invitations are decided.</p>
      <div className="chips center">
        {skills.map((skill) => (
          <button key={skill} className={picked.includes(skill) ? "chip active" : "chip"}
            onClick={() => toggle(skill)}>{skill}</button>
        ))}
      </div>
      <div className="candidate-grid demo-grid">
        {results.map((p) => (
          <div key={p.id} className="candidate">
            <div className="candidate-head"><Avatar name={p.name} />
              <div><strong>{p.name}</strong><small>{p.headline}</small></div>
              <span className="match-score">{p.demo_score}%</span></div>
            <div className="match-bar"><div style={{ width: `${p.demo_score}%` }} /></div>
            <small className="muted">Matches {p.hits}/{picked.length} picked skills
              {p.rising_talent ? " · Rising Talent" : ""}</small>
          </div>
        ))}
        {results.length === 0 && <div className="card empty">Pick a skill above to see matches.</div>}
      </div>
      <button className="btn primary big" onClick={start}>Get my real shortlist</button>
    </section>
  );
}

/* ------------------------------------------------------------------ auth */
function AuthPage({ onAuth, go, showToast }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", username: "", email: "", password: "", role: "FREELANCER", headline: "", skills: "" });
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault(); setBusy(true);
    try {
      const body = mode === "login"
        ? { username: form.username, password: form.password }
        : { ...form, skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean) };
      onAuth(await api(mode === "login" ? "/auth/login/" : "/auth/register/", { method: "POST", body }));
    } catch (err) { showToast(err.message); } finally { setBusy(false); }
  };
  const demo = async (username) => {
    setBusy(true);
    for (let attempt = 0; attempt < 6; attempt++) {
      try {
        onAuth(await api("/auth/login/", { method: "POST",
          body: { username, password: "demo12345" } }));
        setBusy(false);
        return;
      } catch (err) {
        if (attempt === 5) {
          showToast("Backend is not ready yet. Keep the two black windows open, "
            + "wait 30 seconds, then click Demo again.");
        } else {
          await new Promise((r) => setTimeout(r, 3000));
        }
      }
    }
    setBusy(false);
  };

  return (
    <div className="auth-wrap">
      <button className="logo logo-btn" onClick={() => go("home")} title="FlexFlow home">flex<span>flow</span></button>
      <div className="auth-card">
        <button className="logo logo-btn" onClick={() => go("home")} title="FlexFlow home">flex<span>flow</span></button>
        <h2>{mode === "login" ? "Welcome back" : "Create your account"}</h2>
        <p className="muted">{mode === "login" ? "Sign in to continue to your workspace." : "Join as a client or a freelancer. It takes a minute."}</p>
        <form onSubmit={submit}>
          {mode === "register" && <>
            <label>Full name<input required value={form.name} onChange={set("name")} placeholder="Your name" /></label>
            <label>I am a
              <div className="role-toggle">
                <button type="button" className={form.role === "CLIENT" ? "active" : ""} onClick={() => setForm({ ...form, role: "CLIENT" })}>Client, hiring</button>
                <button type="button" className={form.role === "FREELANCER" ? "active" : ""} onClick={() => setForm({ ...form, role: "FREELANCER" })}>Freelancer</button>
              </div>
            </label>
          </>}
          <label>Username<input required value={form.username} onChange={set("username")} placeholder="username" /></label>
          {mode === "register" && <label>Email<input required type="email" value={form.email} onChange={set("email")} placeholder="you@example.com" /></label>}
          <label>Password<input required type="password" value={form.password} onChange={set("password")} placeholder="At least 8 characters" /></label>
          {mode === "register" && form.role === "FREELANCER" && <>
            <label>Headline<input value={form.headline} onChange={set("headline")} placeholder="React developer" /></label>
            <label>Skills (comma separated)<input value={form.skills} onChange={set("skills")} placeholder="React, JavaScript, Django" /></label>
          </>}
          <button className="btn primary full big" disabled={busy}>{busy ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}</button>
        </form>
        <p className="muted center">
          {mode === "login" && <button className="link" onClick={async () => {
            const ident = await askText("Forgot password — enter your username or email");
            if (!ident) return;
            try {
              const r = await api("/auth/forgot-password/", { method: "POST", body: { identifier: ident } });
              const code = await askText(`Your reset code is ${r.reset_code}. Enter it here to continue`);
              if (!code) return;
              const np = await askText("Enter a new password (at least 8 characters)");
              if (!np) return;
              const done = await api("/auth/reset-password/", { method: "POST", body: { code, new_password: np } });
              await askModal({ title: done.message, type: "confirm", confirmText: "Sign in" });
            } catch (e) { await askModal({ title: e.message, type: "confirm", confirmText: "OK" }); }
          }}>Forgot password?</button>}
          {mode === "login" ? "New to FlexFlow? " : "Already have an account? "}
          <button className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "Create account" : "Sign in"}</button>
        </p>
        <div className="demo-box">
          <strong>Try the demo</strong>
          <div className="row">
            <button className="btn outline" disabled={busy} onClick={() => demo("client")}>Demo client</button>
            <button className="btn outline" disabled={busy} onClick={() => demo("freelancer")}>Demo freelancer</button>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ----------------------------------------------------------------- shell */
function Sidebar({ user, page, go, logout }) {
  const items = user.role === "CLIENT"
    ? [["dashboard", "▦ Dashboard"], ["post", "＋ Post a job"], ["jobs", "▤ My jobs"], ["services", "▣ Services"], ["talent", "◎ Find talent"], ["messages", "✉ Messages"], ["wallet", "▣ Wallet"], ["profile", "◉ Profile"]]
    : [["dashboard", "▦ Dashboard"], ["opportunities", "⚡ Opportunities"], ["browse", "⌕ Browse jobs"], ["services", "▣ Services"], ["jobs", "▤ My contracts"], ["talent", "◎ Talent"], ["messages", "✉ Messages"], ["wallet", "▣ Wallet"], ["profile", "◉ Profile"]];
  return (
    <aside className="sidebar">
      <button className="logo light logo-btn" onClick={() => go("home")} title="FlexFlow home">flex<span>flow</span></button>
      <div className="side-user"><Avatar name={user.name} /><div><strong>{user.name}</strong><small>{user.role === "CLIENT" ? "Client" : "Freelancer"}</small></div></div>
      <nav>
        {items.map(([key, label]) => (
          <button key={key} className={page === key ? "side-link active" : "side-link"} onClick={() => go(key)}>{label}</button>
        ))}
      </nav>
      <button className="side-link logout" onClick={logout}>⎋ Sign out</button>
    </aside>
  );
}

function Topbar({ user, go, goBack, dark, setDark, showToast }) {
  const [notes, setNotes] = useState([]);
  const [msgUnread, setMsgUnread] = useState(0);
  useEffect(() => {
    const tick = () => api("/messages/unread-count/")
      .then((d) => setMsgUnread(d.unread)).catch(() => {});
    tick(); const t = setInterval(tick, 5000); return () => clearInterval(t);
  }, []);
  const [open, setOpen] = useState(false);
  const load = () => api("/notifications/").then((fresh) => {
    setNotes((old) => {
      const oldUnread = old.filter((n) => !n.is_read).length;
      const newUnread = fresh.filter((n) => !n.is_read).length;
      if (old.length && newUnread > oldUnread && showToast) {
        const latest = fresh.find((n) => !n.is_read);
        if (latest) showToast(`🔔 ${latest.title}`);
      }
      return fresh;
    });
  }).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t); }, []);
  const unread = notes.filter((n) => !n.is_read).length;
  return (
    <div className="topbar">
      <button className="icon-btn back-btn" onClick={() => goBack()} title="Go back">←</button>
      <div><strong>{user.role === "CLIENT" ? "Client workspace" : "Freelancer workspace"}</strong>
        <small>{user.headline || user.location}</small></div>
      <div className="top-actions">
        <button className="icon-btn theme-btn" onClick={() => setDark(!dark)} title="Toggle dark mode">{dark ? "☀ Light" : "◐ Dark"}</button>
        <button className="icon-btn bell-wrap" onClick={() => go("messages")} title="Messages">
          ✉{msgUnread > 0 && <span className="badge">{msgUnread}</span>}</button>
        <div className="bell-wrap">
          <button className="icon-btn" onClick={() => { setOpen(!open); load(); }} title="Notifications">
            🔔{unread > 0 && <span className="badge">{unread}</span>}
          </button>
          {open && (
            <div className="dropdown">
              <div className="dropdown-head"><strong>Notifications</strong>
                <button className="link" onClick={async () => { await api("/notifications/", { method: "POST" }); load(); }}>Mark all read</button></div>
              {notes.length === 0 && <p className="muted">Nothing yet.</p>}
              {notes.slice(0, 8).map((n) => (
                <div key={n.id} className={n.is_read ? "note" : "note unread"}>
                  <strong>{n.title}</strong><p>{n.body}</p>
                </div>
              ))}
            </div>
          )}
        </div>
        <Avatar name={user.name} size={38} />
      </div>
    </div>
  );
}

/* ------------------------------------------------------------- dashboard */
function Dashboard({ user, go }) {
  const [data, setData] = useState(null);
  useEffect(() => { api("/dashboard/").then(setData).catch(() => {}); }, []);
  if (!data) return <div><div className="skeleton sk-title" /><div className="stat-grid">
    {[1,2,3,4].map((i) => <div key={i} className="skeleton sk-card" />)}</div>
    <div className="skeleton sk-row" /><div className="skeleton sk-row" /></div>;
  const cards = user.role === "CLIENT"
    ? [["Total jobs", data.total_jobs], ["Active contracts", data.active], ["Completed", data.completed], ["Total spent", money(data.total_spent)]]
    : [["Pending invitations", data.pending_invitations], ["Active contracts", data.active], ["Completed", data.completed], ["Fairness points", `${data.points}/10`], ["Wallet", money(data.wallet_balance)], ["Rating", data.rating ? `${data.rating}/5` : "New"]];
  return (
    <div>
      <div className="page-head">
        <div><h1>Hello, {user.name.split(" ")[0]}</h1>
          <p className="muted">{user.role === "CLIENT" ? "Post a job and let AI find your best matches." : "Your matched opportunities and contracts in one place."}</p></div>
        {user.role === "CLIENT"
          ? <button className="btn primary big" onClick={() => go("post")}>＋ Post a job</button>
          : <button className="btn primary big" onClick={() => go("opportunities")}>View opportunities</button>}
      </div>
      <div className="stat-grid">
        {cards.map(([label, value]) => <div key={label} className="stat-card"><small>{label}</small><strong>{value}</strong></div>)}
      </div>
      <div className="two-col dash-extra">
        <DeadlineCalendar jobs={data.recent_jobs} go={go} />
        <div className="card"><h3>Activity overview</h3>
          {[["Active", data.active], ["Completed", data.completed],
            ["Total", data.total_jobs ?? data.recent_jobs.length]].map(([label, v]) => (
            <div key={label} className="score-bar"><span>{label}</span>
              <div className="match-bar"><div style={{ width: `${Math.min(100, (v || 0) * 20)}%` }} /></div>
              <strong>{v || 0}</strong></div>
          ))}
          <p className="muted">Keep contracts moving: submit, review and release on time to grow your rating.</p>
        </div>
      </div>
      <h2 className="section-title">Recent {user.role === "CLIENT" ? "jobs" : "contracts"}</h2>
      {data.recent_jobs.length === 0
        ? <div className="card empty">Nothing here yet. {user.role === "CLIENT" ? "Post your first job to see AI matches." : "Accept an invitation to start your first contract."}</div>
        : <div className="list">{data.recent_jobs.map((j) => <JobRow key={j.id} job={j} go={go} />)}</div>}
    </div>
  );
}

function DeadlineCalendar({ jobs, go }) {
  const now = new Date();
  const year = now.getFullYear(), month = now.getMonth();
  const first = new Date(year, month, 1).getDay();
  const days = new Date(year, month + 1, 0).getDate();
  const byDay = {};
  jobs.filter((j) => j.deadline).forEach((j) => {
    const d = new Date(j.deadline);
    if (d.getFullYear() === year && d.getMonth() === month)
      (byDay[d.getDate()] = byDay[d.getDate()] || []).push(j);
  });
  const cells = [...Array(first).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  return (
    <div className="card"><h3>Deadlines · {now.toLocaleString(undefined, { month: "long", year: "numeric" })}</h3>
      <div className="calendar">
        {["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map((d) => <span key={d} className="cal-head">{d}</span>)}
        {cells.map((day, i) => (
          <span key={i} className={`cal-day ${day === now.getDate() ? "today" : ""} ${day && byDay[day] ? "has-job" : ""}`}
            title={day && byDay[day] ? byDay[day].map((j) => j.title).join(", ") : ""}
            onClick={() => day && byDay[day] && go("workspace", byDay[day][0].id)}>
            {day || ""}{day && byDay[day] ? <i>●</i> : null}
          </span>
        ))}
      </div>
      {Object.keys(byDay).length === 0 && <p className="muted">No deadlines this month.</p>}
    </div>
  );
}

function JobRow({ job, go }) {
  return (
    <div className="job-row" onClick={() => go("workspace", job.id)}>
      <div className="job-main">
        <strong>{job.title}</strong>
        <small>{job.category_name} · {job.experience_level} · by {job.client_name}
          {job.freelancer_name ? ` · with ${job.freelancer_name}` : ""}</small>
        <div className="chips small">{job.skill_names.map((s) => <span key={s} className="chip">{s}</span>)}</div>
      </div>
      <div className="job-side"><strong>{money(job.budget)}</strong>
        <span className={`status st-${job.status}`}>{STATUS_LABEL[job.status] || job.status}</span></div>
    </div>
  );
}

function Jobs({ user, go }) {
  const [jobs, setJobs] = useState([]);
  const [filter, setFilter] = useState("ALL");
  const [q, setQ] = useState("");
  const [view, setView] = useState("list");
  useEffect(() => { api("/jobs/?scope=mine").then(setJobs).catch(() => {}); }, []);
  const shown = jobs.filter((j) => (filter === "ALL" || j.status === filter)
    && (!q || (j.title + " " + j.skill_names.join(" ")).toLowerCase().includes(q.toLowerCase())));
  return (
    <div>
      <div className="page-head"><div><h1>{user.role === "CLIENT" ? "My jobs" : "My contracts"}</h1>
        <p className="muted">Track every job from invitation to payment.</p></div>
        {user.role === "CLIENT" && <button className="btn primary" onClick={() => go("post")}>＋ Post a job</button>}</div>
      <div className="row"><input className="search" value={q} onChange={(e) => setQ(e.target.value)}
        placeholder="Search by title or skill..." /></div>
      <div className="chips">
        {["ALL", "OPEN", "INVITED", "ACTIVE", "IN_REVIEW", "COMPLETED"].map((f) => (
          <button key={f} className={filter === f ? "chip active" : "chip"} onClick={() => setFilter(f)}>
            {f === "ALL" ? "All" : STATUS_LABEL[f]}</button>
        ))}
      </div>
      <div className="chips">
        <button className={view === "list" ? "chip active" : "chip"} onClick={() => setView("list")}>☰ List view</button>
        <button className={view === "board" ? "chip active" : "chip"} onClick={() => setView("board")}>▦ Board view</button>
      </div>
      {view === "board" ? (
        <div className="board">
          {[["OPEN", "Open"], ["INVITED", "Invited"], ["ACTIVE", "Active"], ["IN_REVIEW", "In review"], ["COMPLETED", "Done"]].map(([status, label]) => (
            <div key={status} className="board-col"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => go("workspace", Number(e.dataTransfer.getData("jobId")))}>
              <h4>{label} <span>{jobs.filter((j) => j.status === status).length}</span></h4>
              {jobs.filter((j) => j.status === status).map((j) => (
                <div key={j.id} className="board-card" draggable
                  onDragStart={(e) => e.dataTransfer.setData("jobId", j.id)}
                  onClick={() => go("workspace", j.id)}>
                  <strong>{j.title}</strong><small>{money(j.budget)} · {j.category_name}</small>
                  <div className="chips small">{j.skill_names.slice(0, 3).map((x) => <span key={x} className="chip">{x}</span>)}</div>
                </div>
              ))}
            </div>
          ))}
        </div>
      ) : shown.length === 0 ? <div className="card empty">No jobs in this state yet.</div>
        : <div className="list">{shown.map((j) => <JobRow key={j.id} job={j} go={go} />)}</div>}
    </div>
  );
}

/* -------------------------------------------------------------- post job */
function PostJob({ go, goBack, showToast, editing, clearEditing }) {
  const [step, setStep] = useState(1);
  const [form, setForm] = useState(editing ? {
    title: editing.title, category: editing.category_name || "Web Development",
    budget: editing.budget, deadline: editing.deadline || "",
    experience_level: editing.experience_level,
    description: editing.description,
    skills: (editing.skill_names || []).join(", "),
    contract_type: editing.contract_type || "FIXED",
    hourly_rate: editing.hourly_rate || "",
  } : { title: "", category: "Web Development", budget: "", deadline: "", experience_level: "Intermediate", description: "", skills: "", contract_type: "FIXED", hourly_rate: "" });
  const [refined, setRefined] = useState(null);
  const [job, setJob] = useState(null);
  const [candidates, setCandidates] = useState([]);
  const [selected, setSelected] = useState([]);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const [refineCount, setRefineCount] = useState(0);
  const runRefine = async (again = false) => {
    if (!form.title || form.description.trim().length < 10) return showToast("Add a title and a short draft first.");
    setBusy(true);
    try {
      const body = again && refined
        ? { ...form, description: refined.refined }
        : form;
      const result = await api("/ai/refine/", { method: "POST", body });
      setRefined(result); setStep(2);
      setRefineCount((c) => c + 1);
      if (again) showToast("Refined again. Edit it or refine as many times as you like.");
    } catch (e) { showToast(e.message); } finally { setBusy(false); }
  };

  const publish = async (useRefined) => {
    setBusy(true);
    try {
      const skills = [...new Set([
        ...form.skills.split(",").map((s) => s.trim()).filter(Boolean),
        ...(useRefined ? refined.skills : []),
      ])];
      if (editing) {
        await api(`/jobs/${editing.id}/`, { method: "PATCH", body: {
          ...form, budget: form.budget || 0, skills,
          description: useRefined ? refined.refined : form.description,
        }});
        showToast("Job updated.");
        if (clearEditing) clearEditing();
        go("workspace", editing.id);
        return;
      }
      const created = await api("/jobs/", { method: "POST", body: {
        ...form, budget: form.budget || 0, skills,
        description: useRefined ? refined.refined : form.description,
        original_description: form.description,
        ai_suggestions: refined ? refined.missing : [],
      }});
      setJob(created);
      setCandidates(await api(`/jobs/${created.id}/candidates/`));
      setStep(3);
    } catch (e) { showToast(e.message); } finally { setBusy(false); }
  };

  const sendInvites = async () => {
    if (!selected.length) return showToast("Select at least one freelancer.");
    setBusy(true);
    try {
      const res = await api(`/jobs/${job.id}/invite/`, { method: "POST", body: { freelancer_ids: selected } });
      showToast(`${res.invited} invitation(s) sent. First to accept starts the contract.`);
      go("workspace", job.id);
    } catch (e) { showToast(e.message); } finally { setBusy(false); }
  };

  return (
    <div>
      <div className="page-head"><div><h1>{editing ? "Edit job" : "Post a job"}</h1>
        <p className="muted">{editing ? "Same form as posting — change anything, refine again if you like, then save." : "Write it short. AI refines it, then fair matching finds your people."}</p></div></div>
      <div className="row">
        <button className="btn ghost" onClick={() => step > 1 ? setStep(step - 1) : goBack("dashboard")}>
          ← Back</button>
      </div>
      <div className="steps">
        {(editing ? ["1 · Edit details", "2 · AI refine", "3 · Save"] : ["1 · Draft", "2 · AI refine", "3 · Invite talent"]).map((label, i) => (
          <span key={label} className={step === i + 1 ? "step-pill active" : step > i + 1 ? "step-pill done" : "step-pill"}>{label}</span>
        ))}
      </div>

      {step === 1 && (
        <div className="card form-card">
          <label>Job title<input value={form.title} onChange={set("title")} placeholder="Build a React dashboard for my shop" /></label>
          <div className="form-grid">
            <label>Category<select value={form.category} onChange={set("category")}>
              {["Web Development", "Mobile App", "UI/UX Design", "Data & AI", "Writing", "Marketing", "Video & Animation"].map((c) => <option key={c}>{c}</option>)}
            </select></label>
            <label>Budget (USD)<input type="number" min="0" value={form.budget} onChange={set("budget")} placeholder="450" /></label>
            <label>Deadline<input type="date" value={form.deadline} onChange={set("deadline")} /></label>
            <label>Experience level<select value={form.experience_level} onChange={set("experience_level")}>
              <option>Beginner</option><option>Intermediate</option><option>Expert</option></select></label>
            <label>Contract type<select value={form.contract_type} onChange={set("contract_type")}>
              <option value="FIXED">Fixed price</option><option value="HOURLY">Hourly</option></select></label>
            {form.contract_type === "HOURLY" && (
              <label>Hourly rate (USD)<input type="number" min="0" value={form.hourly_rate}
                onChange={set("hourly_rate")} placeholder="25" /></label>)}
          </div>
          <label>Skills you know you need (comma separated)
            <input value={form.skills} onChange={set("skills")} placeholder="React, JavaScript" /></label>
          <label>Describe the work in your own words
            <textarea rows="6" value={form.description} onChange={set("description")}
              placeholder="Short is fine. Example: need a website for my shop, product list, order page, mobile friendly..." /></label>
          <div className="row">
            <button className="btn primary big" disabled={busy} onClick={runRefine}>
              {busy ? "AI is refining..." : "✦ Refine with AI"}</button>
            {editing && <button className="btn outline big" disabled={busy}
              onClick={() => publish(false)}>Save changes</button>}
          </div>
        </div>
      )}

      {step === 2 && refined && (
        <div>
          <div className="compare">
            <div className="card"><h3>Your draft</h3><p className="pre">{form.description}</p></div>
            <div className="card highlight"><h3>AI refined <span className="chip">{refined.provider}</span>
              {refineCount > 1 && <span className="chip">version {refineCount}</span>}</h3>
              <p className="muted">Edit anything below, or refine again — as many times as you like.</p>
              <textarea className="refine-edit" rows="16" value={refined.refined}
                onChange={(e) => setRefined({ ...refined, refined: e.target.value })} />
              {refined.skills.length > 0 && <><strong>Detected skills</strong>
                <div className="chips small">{refined.skills.map((s) => <span key={s} className="chip">{s}</span>)}</div></>}
              {refined.missing.length > 0 && <><strong>Still missing</strong>
                <ul className="reasons">{refined.missing.map((m) => <li key={m}>{m}</li>)}</ul></>}
            </div>
          </div>
          <div className="row">
            <button className="btn ghost" onClick={() => setStep(1)}>← Edit draft</button>
            <button className="btn outline" disabled={busy} onClick={() => runRefine(true)}>
              {busy ? "Refining..." : "↻ Refine again"}</button>
            <button className="btn outline" disabled={busy} onClick={() => publish(false)}>{editing ? "Save my text" : "Use my draft"}</button>
            <button className="btn primary big" disabled={busy} onClick={() => publish(true)}>
              {busy ? "Saving..." : editing ? "Use AI version and save →" : "Use AI version and find talent →"}</button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div>
          <h2 className="section-title">Best matches for “{job.title}”</h2>
          <p className="muted">Ranked by skill, rating, budget fit and availability. Rising Talent is interleaved so skilled newcomers stay visible.</p>
          {candidates.length === 0 && <div className="card empty">No freelancer matches these skills yet. Try adding broader skills.</div>}
          <div className="candidate-grid">
            {candidates.map((c) => (
              <div key={c.id} className={selected.includes(c.id) ? "candidate selected" : "candidate"}>
                <div className="candidate-head"><Avatar name={c.name} />
                  <div><strong>{c.name}</strong><small>{c.headline}</small></div>
                  <span className="match-score">{Math.round(c.match_score)}%</span></div>
                <div className="match-bar"><div style={{ width: `${c.match_score}%` }} /></div>
                <div className="candidate-meta">
                  <span>Skill match {c.skill_match}%</span>
                  <span>{c.rating ? `★ ${c.rating}` : "New on FlexFlow"}</span>
                  <span>{money(c.hourly_rate)}/hr</span>
                  {c.rising_talent && <span className="rising">Rising Talent</span>}
                  <Presence person={c} />
                </div>
                <div className="chips small">{c.skills.map((s) => <span key={s.name} className="chip">{s.name}</span>)}</div>
                <ul className="reasons">{c.match_reasons.slice(0, 3).map((r) => <li key={r}>{r}</li>)}</ul>
                <button className={selected.includes(c.id) ? "btn primary full" : "btn outline full"}
                  disabled={c.already_invited}
                  onClick={() => setSelected(selected.includes(c.id) ? selected.filter((x) => x !== c.id) : [...selected, c.id])}>
                  {c.already_invited ? "Already invited" : selected.includes(c.id) ? "✓ Selected" : "Select to invite"}</button>
              </div>
            ))}
          </div>
          <div className="sticky-bar">
            <span>{selected.length} selected</span>
            <button className="btn primary big" disabled={busy || !selected.length} onClick={sendInvites}>
              {busy ? "Sending..." : "Send exclusive invitations"}</button>
          </div>
        </div>
      )}
    </div>
  );
}

/* ----------------------------------------------------------- opportunities */
function Opportunities({ go, showToast }) {
  const [invitations, setInvitations] = useState([]);
  const load = () => api("/invitations/").then(setInvitations).catch(() => {});
  useEffect(() => { load(); }, []);
  const respond = async (inv, action) => {
    try {
      const res = await api(`/invitations/${inv.id}/respond/`, { method: "POST", body: { action } });
      if (action === "accept") { showToast("Contract started. Money is kept safe."); go("workspace", res.job.id); }
      else { showToast("Invitation declined."); load(); }
    } catch (e) { showToast(e.message); load(); }
  };
  return (
    <div>
      <div className="page-head"><div><h1>Opportunities</h1>
        <p className="muted">Exclusive invitations matched to your skills. First to accept gets the contract.</p></div></div>
      {invitations.length === 0 && <div className="card empty">No invitations yet. Keep your profile and skills updated so matching can find you.</div>}
      <div className="list">
        {invitations.map((inv) => (
          <div key={inv.id} className="card invite-row">
            <div className="job-main">
              <strong>{inv.job.title}</strong>
              <small>Client {inv.job.client_name} · {money(inv.job.budget)} · {inv.job.experience_level}
                {inv.job.deadline ? ` · deadline ${inv.job.deadline}` : ""}</small>
              <p className="muted clamp">{inv.job.description}</p>
              <div className="chips small">{inv.job.skill_names.map((s) => <span key={s} className="chip">{s}</span>)}</div>
              <ul className="reasons">{inv.match_reasons.slice(0, 3).map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
            <div className="invite-side">
              <span className="match-score">{Math.round(inv.match_score)}% match</span>
              <span className={`status st-${inv.status}`}>{STATUS_LABEL[inv.status]}</span>
              {inv.status === "PENDING" && <>
                <button className="btn primary" onClick={() => respond(inv, "accept")}>Accept and start</button>
                <button className="btn ghost" onClick={() => respond(inv, "reject")}>Decline</button>
              </>}
              {inv.status === "ACCEPTED" && <button className="btn outline" onClick={() => go("workspace", inv.job.id)}>Open workspace</button>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------- workspace */
function Workspace({ jobId, user, go, goBack, showToast, onEdit }) {
  const [job, setJob] = useState(null);
  const [submit, setSubmit] = useState({ message: "", link: "" });
  const [file, setFile] = useState(null);
  const [rating, setRating] = useState(5);
  const [milestone, setMilestone] = useState({ title: "", amount: "" });
  const [comment, setComment] = useState("");
  const [note, setNote] = useState("");
  const load = () => { if (jobId) api(`/jobs/${jobId}/`).then(setJob).catch((e) => showToast(e.message)); };
  useEffect(() => { load(); }, [jobId]);
  if (!jobId) return <div className="card empty">Open a job from your list to see its workspace.</div>;
  if (!job) return <div className="card">Loading workspace...</div>;

  const isClient = user.id === job.client;
  const isFreelancer = user.id === job.freelancer;
  const stages = ["OPEN", "ACTIVE", "IN_REVIEW", "COMPLETED"];
  const stageIndex = job.status === "INVITED" ? 0 : job.status === "REVISION" ? 1 : stages.indexOf(job.status);

  const doSubmit = async () => {
    const form = new FormData();
    form.append("message", submit.message); form.append("link", submit.link);
    if (file) form.append("file", file);
    try { await api(`/jobs/${job.id}/submit/`, { method: "POST", form }); showToast("Work submitted for review."); load(); }
    catch (e) { showToast(e.message); }
  };
  const doReview = async (action) => {
    try {
      await api(`/jobs/${job.id}/review/`, { method: "POST", body: { action, note } });
      showToast(action === "approve" ? "Approved. Payment sent to the freelancer." : "Revision requested.");
      load();
    } catch (e) { showToast(e.message); }
  };
  const respondInterest = async (interest, action) => {
    try {
      await api(`/interests/${interest.id}/respond/`, { method: "POST", body: { action } });
      showToast(action === "accept" ? "Invitation sent to the freelancer." : "Interest declined.");
      load();
    } catch (e) { showToast(e.message); }
  };
  const expressInterest = async () => {
    let draft = "";
    try { draft = (await api(`/jobs/${job.id}/pitch/`, { method: "POST" })).pitch; } catch {}
    const message = await askText(`Why are you right for "${job.title}"?`, draft);
    if (!message) return;
    try { await api(`/jobs/${job.id}/interest/`, { method: "POST", body: { message } });
      showToast("Interest sent. The client has been notified."); load(); }
    catch (e) { showToast(e.message); }
  };
  const messageClient = async () => {
    const content = await askText(`Message to ${job.client_name} about "${job.title}"`);
    if (!content) return;
    try { await api("/messages/", { method: "POST", body: { recipient: job.client, content } });
      showToast("Message sent to the client."); }
    catch (e) { showToast(e.message); }
  };
  const doRate = async () => {
    try { await api(`/jobs/${job.id}/rate/`, { method: "POST", body: { rating, comment } }); showToast("Review saved. Thank you."); load(); }
    catch (e) { showToast(e.message); }
  };

  return (
    <div>
      <button className="btn ghost" onClick={() => goBack("jobs")}>← Back</button>
      <div className="page-head"><div><h1>{job.title}</h1>
        <p className="muted">{job.category_name} · Client {job.client_name}
          {job.freelancer_name ? ` · Freelancer ${job.freelancer_name}` : " · Not assigned yet"}
          {job.deadline ? ` · Deadline ${job.deadline}` : ""}</p></div>
        <div className="job-side"><strong className="big-money">{money(job.budget)}</strong>
          <span className={`status st-${job.status}`}>{STATUS_LABEL[job.status]}</span>
          {job.escrow_held && <small>🔒 Money kept safe</small>}</div></div>

      <div className="progress">
        {["Open", "Active", "Review", "Done"].map((label, i) => (
          <div key={label} className={i <= stageIndex ? "progress-step done" : "progress-step"}>
            <span>{i + 1}</span>{label}</div>
        ))}
      </div>

      <div className="two-col">
        <div>
          <div className="card"><h3>Job brief</h3><p className="pre">{job.description}</p>
            <div className="chips small">{job.skill_names.map((s) => <span key={s} className="chip">{s}</span>)}</div></div>

          {isClient && job.invitations.length > 0 && (
            <div className="card"><h3>Freelancers for this job</h3>
              {job.invitations.map((inv) => (
                <div key={inv.id} className="tracker-row"><Avatar name={inv.freelancer_name} size={34} />
                  <span>{inv.freelancer_name}</span><span>{Math.round(inv.match_score)}% match</span>
                  <span className={`status st-${inv.status}`}>{STATUS_LABEL[inv.status]}</span></div>
              ))}</div>
          )}

          {isClient && (job.interests || []).length > 0 && (
            <div className="card"><h3>Freelancers interested in this job</h3>
              {job.interests.map((i) => (
                <div key={i.id} className="submission">
                  <div className="candidate-head"><Avatar name={i.freelancer_name} size={36} />
                    <div><strong>{i.freelancer_name}</strong><small>{i.freelancer_headline}</small></div>
                    <span className={`status st-${i.status}`}>{i.status}</span></div>
                  <p className="pre">{i.message}</p>
                  {i.status === "PENDING" && (
                    <div className="row">
                      <button className="btn primary" onClick={() => respondInterest(i, "accept")}>Accept and invite</button>
                      <button className="btn outline" onClick={() => respondInterest(i, "decline")}>Decline</button>
                    </div>)}
                </div>
              ))}</div>
          )}

          {(job.milestones || []).length > 0 && (
            <div className="card"><h3>Parts of the work</h3>
              {job.milestones.map((m) => (
                <div key={m.id} className="tracker-row">
                  <span>{m.status === "RELEASED" ? "✓" : "◷"} {m.title}</span>
                  <strong>{money(m.amount)}</strong>
                  <span className={`status st-${m.status}`}>{m.status}</span>
                  {isClient && m.status === "PROPOSED" && (<>
                    <button className="btn primary" onClick={async () => {
                      await api(`/milestones/${m.id}/respond/`, { method: "POST", body: { action: "approve" } });
                      showToast("Extra work approved."); load(); }}>Approve</button>
                    <button className="btn outline" onClick={async () => {
                      await api(`/milestones/${m.id}/respond/`, { method: "POST", body: { action: "decline" } });
                      load(); }}>Decline</button></>)}
                  {isClient && m.status === "PENDING" && (
                    <button className="btn primary" onClick={async () => {
                      try { await api(`/milestones/${m.id}/release/`, { method: "POST" });
                        showToast("Payment for this part sent to the freelancer."); load(); }
                      catch (e) { showToast(e.message); }
                    }}>Release</button>)}
                </div>
              ))}</div>
          )}
          {(isClient || isFreelancer) && ["ACTIVE", "IN_REVIEW", "REVISION", "INVITED"].includes(job.status) && (
            <div className="card form-card"><h3>{isFreelancer ? "Ask for extra work" : "Add a part of the work"}</h3>
              <p className="muted">Split the budget into stages and release each part as work lands.</p>
              <div className="row">
                <input className="search" placeholder="Name of this part, e.g. Homepage done"
                  value={milestone.title} onChange={(e) => setMilestone({ ...milestone, title: e.target.value })} />
                <input className="rate-input" type="number" placeholder="$"
                  value={milestone.amount} onChange={(e) => setMilestone({ ...milestone, amount: e.target.value })} />
                <button className="btn primary" onClick={async () => {
                  try { await api(`/jobs/${job.id}/milestones/`, { method: "POST", body: milestone });
                    setMilestone({ title: "", amount: "" }); showToast(isFreelancer ? "Extra work proposed to client." : "Work part added."); load(); }
                  catch (e) { showToast(e.message); }
                }}>Add</button>
              </div></div>
          )}

          <div className="card"><h3>Workroom</h3>
            <p className="muted">Everything for this contract in one place:
              job details, work parts, finished work, interviews and problems.</p>
            <div className="chips">
              <span className="chip">{job.contract_type === "HOURLY" ? `Hourly ${money(job.hourly_rate)}/hr` : "Fixed price"}</span>
              <span className="chip">{(job.milestones || []).length} milestones</span>
              <span className="chip">{job.submissions.length} submissions</span>
              <span className="chip">{(job.interviews || []).length} interviews</span>
              <span className="chip">{(job.disputes || []).length} disputes</span>
            </div>
            {(job.interviews || []).map((iv) => (
              <div key={iv.id} className="tracker-row"><span>🎥 Interview with {iv.freelancer_name}</span>
                <small>{new Date(iv.slot).toLocaleString()}</small>
                <a href={iv.meeting_link} target="_blank" rel="noreferrer">Join</a></div>
            ))}
            {(job.disputes || []).map((d) => (
              <div key={d.id} className="submission"><strong>⚠ Dispute by {d.raised_by_name}</strong>
                <span className="status st-PENDING">{d.status}</span><p>{d.reason}</p></div>
            ))}
          </div>

          {job.contract_type === "HOURLY" && (
            <div className="card"><h3>Time tracker</h3>
              <p>Tracked <strong>{job.tracked_hours} hours</strong> · Weekly invoice total{" "}
                <strong>{money(job.hourly_total)}</strong> at {money(job.hourly_rate)}/hr</p>
              {(job.time_entries || []).map((e) => (
                <div key={e.id} className="tracker-row"><span>{Math.floor(e.minutes / 60)}h {e.minutes % 60}m</span>
                  <span>{e.note}</span><small>{new Date(e.created_at).toLocaleString()}</small></div>
              ))}
              {isFreelancer && (
                <div className="row">
                  <input className="rate-input" type="number" placeholder="Minutes" id="time-minutes" />
                  <input className="search" placeholder="What did you work on?" id="time-note" />
                  <button className="btn primary" onClick={async () => {
                    try { await api(`/jobs/${job.id}/time/`, { method: "POST", body: {
                      minutes: Number(document.getElementById("time-minutes").value),
                      note: document.getElementById("time-note").value } });
                      showToast("Time logged."); load(); }
                    catch (e) { showToast(e.message); }
                  }}>Log time</button>
                </div>)}
            </div>
          )}

          {job.submissions.length > 0 && (
            <div className="card"><h3>Submissions</h3>
              {job.submissions.map((s) => (
                <div key={s.id} className="submission"><strong>{s.freelancer_name}</strong>
                  <p className="pre">{s.message}</p>
                  {s.link && <a href={s.link} target="_blank" rel="noreferrer">{s.link}</a>}
                  <small>{new Date(s.created_at).toLocaleString()}</small></div>
              ))}</div>
          )}

          {job.reviews.length > 0 && (
            <div className="card"><h3>Reviews</h3>
              {job.reviews.map((r) => (
                <div key={r.id} className="submission"><strong>{r.reviewer_name}</strong> <Stars value={r.rating} />
                  <p>{r.comment}</p></div>
              ))}</div>
          )}
        </div>

        <div>
          {user.role === "FREELANCER" && ["OPEN", "INVITED"].includes(job.status) && !isFreelancer && (
            <div className="card form-card"><h3>Interested in this job?</h3>
              {job.my_interest
                ? <p className="muted">You expressed interest. Status: <strong>{job.my_interest.status}</strong>.
                    {job.my_interest.status === "ACCEPTED" ? " Check Opportunities to accept the invitation." : ""}</p>
                : <><p className="muted">Reach out to {job.client_name} directly. No bidding, just a short pitch.</p>
                  <button className="btn primary full" onClick={expressInterest}>I'm interested</button></>}
              <button className="btn outline full" onClick={messageClient}>Message client</button>
            </div>
          )}
          {isFreelancer && ["ACTIVE", "REVISION"].includes(job.status) && (
            <div className="card form-card"><h3>Submit work</h3>
              <label>Submission notes / links<textarea rows="5" value={submit.message}
                onChange={(e) => setSubmit({ ...submit, message: e.target.value })}
                placeholder="What you delivered, how to run it, links..." /></label>
              <label>Link (GitHub, Figma, Drive)<input value={submit.link}
                onChange={(e) => setSubmit({ ...submit, link: e.target.value })} placeholder="https://..." /></label>
              <label>Attach file<input type="file" onChange={(e) => setFile(e.target.files[0])} /></label>
              <button className="btn primary full" onClick={doSubmit}>Submit for review</button></div>
          )}
          {isClient && job.status === "IN_REVIEW" && (
            <div className="card form-card"><h3>Review delivery</h3>
              <p className="muted">Revisions left: {job.revisions_remaining}</p>
              <label>Revision note (if needed)<textarea rows="3" value={note}
                onChange={(e) => setNote(e.target.value)} placeholder="What should change?" /></label>
              <button className="btn primary full" onClick={() => doReview("approve")}>Approve and release payment</button>
              <button className="btn outline full" onClick={() => doReview("revision")}>Request revision</button></div>
          )}
          {job.status === "COMPLETED" && (isClient || isFreelancer) && (
            <div className="card form-card"><h3>🎉 Project completed</h3>
              <p className="muted">Payment sent to the freelancer. Leave a review to help the community.</p>
              <label>Rating<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>
                {[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{"★".repeat(n)} ({n})</option>)}</select></label>
              <label>Comment<textarea rows="3" value={comment} onChange={(e) => setComment(e.target.value)}
                placeholder="How was the experience?" /></label>
              <button className="btn primary full" onClick={doRate}>Save review</button></div>
          )}
          <div className="card form-card"><h3>Contract actions</h3>
            {isClient && job.status !== "CANCELLED" && (
              <button className="btn outline full" onClick={() => onEdit(job)}>✎ Edit job</button>)}
            {isClient && job.status !== "CANCELLED" && (
              <button className="btn outline full danger-btn" onClick={async () => {
                const reason = await askModal({ title: "Why are you deleting this job?",
                  label: "Invited and interested freelancers will be told this reason.",
                  confirmText: "Delete job", danger: true });
                if (!reason) return;
                try { await api(`/jobs/${job.id}/`, { method: "DELETE", body: { reason } });
                  showToast("Job deleted. Reason saved and freelancers notified.");
                  go("jobs"); }
                catch (e) { showToast(e.message); }
              }}>🗑 Delete job (with reason)</button>)}
            {isClient && job.freelancer && (
              <button className="btn outline full" onClick={async () => {
                const slot = await askModal({ title: "Pick interview date and time", type: "datetime", confirmText: "Schedule" });
                if (!slot) return;
                try { await api(`/jobs/${job.id}/interview/`, { method: "POST",
                  body: { freelancer: job.freelancer, slot: new Date(slot).toISOString() } });
                  showToast("Interview scheduled."); load(); }
                catch (e) { showToast(e.message); }
              }}>🎥 Schedule interview</button>)}
            <button className="btn outline full" onClick={async () => {
              const token = localStorage.getItem("flexflow_token");
              const res = await fetch(`${BASE}/jobs/${job.id}/invoice/`,
                { headers: { Authorization: `Token ${token}` } });
              const blob = await res.blob();
              const a = document.createElement("a");
              a.href = URL.createObjectURL(blob);
              a.download = `flexflow-invoice-${job.id}.txt`; a.click();
            }}>⬇ Download invoice</button>
            {isClient && ["ACTIVE", "IN_REVIEW", "REVISION"].includes(job.status) && (
              <button className="btn outline full" onClick={async () => {
                if (!(await askModal({ title: "Cancel this work and return the money to your wallet?", type: "confirm", confirmText: "Cancel contract", danger: true }))) return;
                try { await api(`/jobs/${job.id}/cancel-ghost/`, { method: "POST" });
                  showToast("Work cancelled, money returned."); load(); }
                catch (e) { showToast(e.message); }
              }}>Cancel + refund (freelancer inactive)</button>)}
            {isClient && ["COMPLETED", "CANCELLED"].includes(job.status) && (
              <button className="btn outline full" title="Creates a fresh copy of this job so you can hire again for similar work" onClick={async () => {
                try { const clone = await api(`/jobs/${job.id}/duplicate/`, { method: "POST" });
                  showToast("Job posted again as a new open job."); go("workspace", clone.id); }
                catch (e) { showToast(e.message); }
              }}>↻ Hire again (copy this job)</button>)}
            {(isClient || isFreelancer) && ["ACTIVE", "IN_REVIEW", "REVISION"].includes(job.status) && (
              <button className="btn outline full" onClick={async () => {
                const reason = await askText("Describe the problem for the dispute centre");
                if (!reason) return;
                try { await api(`/jobs/${job.id}/dispute/`, { method: "POST", body: { reason } });
                  showToast("Dispute opened. Support will review."); load(); }
                catch (e) { showToast(e.message); }
              }}>⚠ Problem with this contract? Open dispute</button>)}
          </div>
          <div className="card"><h3>Contract facts</h3>
            <p>Budget <strong>{money(job.budget)}</strong></p>
            <p>Experience <strong>{job.experience_level}</strong></p>
            <p>Revisions left <strong>{job.revisions_remaining}</strong></p>
            <p>Payment safety <strong>{job.escrow_held ? "Held" : job.status === "COMPLETED" ? "Paid out" : "Not started"}</strong></p>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ----------------------------------------------------------------- talent */
function BrowseJobs({ go, showToast }) {
  const [jobs, setJobs] = useState([]);
  const [tab, setTab] = useState("open");
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [categories, setCategories] = useState([]);
  const [sortMatch, setSortMatch] = useState(true);
  const [beginner, setBeginner] = useState(false);
  const [searches, setSearches] = useState([]);
  const [clientProfile, setClientProfile] = useState(null);
  const loadSearches = () => api("/saved-searches/").then(setSearches).catch(() => {});
  useEffect(() => { loadSearches(); }, []);
  const load = () => {
    const params = new URLSearchParams({ scope: tab });
    if (sortMatch) params.set("sort", "match");
    if (q) params.set("q", q);
    if (category) params.set("category", category);
    api(`/jobs/?${params}`).then(setJobs).catch(() => {});
  };
  useEffect(() => { load(); }, [tab, category, sortMatch]);
  useEffect(() => { api("/stats/").then((s) => setCategories(s.categories)).catch(() => {}); }, []);
  const contactClient = async (job, e) => {
    e.stopPropagation();
    const content = await askText(`Message to ${job.client_name} about "${job.title}"`);
    if (!content) return;
    try { await api("/messages/", { method: "POST", body: { recipient: job.client, content } });
      showToast("Message sent to the client."); }
    catch (err) { showToast(err.message); }
  };
  const expressInterest = async (job, e) => {
    e.stopPropagation();
    let draft = "";
    try { draft = (await api(`/jobs/${job.id}/pitch/`, { method: "POST" })).pitch; } catch {}
    const message = await askText(`Why are you right for "${job.title}"?`, draft);
    if (!message) return;
    try { await api(`/jobs/${job.id}/interest/`, { method: "POST", body: { message } });
      showToast("Interest sent. The client has been notified."); }
    catch (err) { showToast(err.message); }
  };
  const toggleSave = async (job, e) => {
    e.stopPropagation();
    try {
      const r = await api(`/jobs/${job.id}/save/`, { method: "POST" });
      setJobs(jobs.map((j) => j.id === job.id ? { ...j, is_saved: r.is_saved } : j)
        .filter((j) => tab !== "saved" || j.is_saved));
      showToast(r.is_saved ? "Job saved." : "Removed from saved.");
    } catch (err) { showToast(err.message); }
  };
  return (
    <div>
      <div className="page-head"><div><h1>Browse jobs</h1>
        <p className="muted">Open jobs on FlexFlow. Save the ones you like; invitations still come through fair matching.</p></div></div>
      <div className="filter-bar">
        <div className="chips">
          <button className={tab === "open" ? "chip active" : "chip"} onClick={() => setTab("open")}>Open jobs</button>
          <button className={tab === "saved" ? "chip active" : "chip"} onClick={() => setTab("saved")}>♥ Saved</button>
        </div>
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {categories.map((c) => <option key={c.id} value={c.name}>{c.name}</option>)}
        </select>
        <input className="search" value={q} onChange={(e) => setQ(e.target.value)}
          placeholder="Search title or skill..." onKeyDown={(e) => e.key === "Enter" && load()} />
        <button className="btn primary" onClick={load}>Search</button>
        <button className={sortMatch ? "chip active" : "chip"} onClick={() => setSortMatch(!sortMatch)}>
          Jobs for me (best match first)</button>
        <button className={beginner ? "chip-btn active" : "chip-btn"}
          onClick={() => setBeginner(!beginner)}>Beginner-friendly (under $200)</button>
        <button className="btn outline" onClick={async () => {
          try { await api("/saved-searches/", { method: "POST", body: { query: q, category } });
            loadSearches(); showToast("Search saved. We will notify you about matching jobs."); }
          catch (e) { showToast(e.message); }
        }}>🔔 Alert me for this search</button>
      </div>
      {searches.length > 0 && (
        <div className="chips"><span className="muted">Saved searches:</span>
          {searches.map((sv) => (
            <span key={sv.id} className="chip">{sv.query || sv.category}
              <button className="chip-x" onClick={async () => {
                await api("/saved-searches/", { method: "DELETE", body: { id: sv.id } });
                loadSearches();
              }}>✕</button></span>
          ))}
        </div>)}
      {jobs.length === 0 ? <div className="card empty">{tab === "saved" ? "No saved jobs yet. Tap the heart on any open job." : "No open jobs match right now."}</div>
        : <div className="list">{(beginner ? jobs.filter((job) => Number(job.budget) <= 200) : jobs).map((j) => (
          <div key={j.id} className="job-row" onClick={() => go("workspace", j.id)}>
            <div className="job-main"><strong>{j.title}</strong>
              {j.my_match !== undefined && <span className="match-badge">{Math.round(j.my_match)}% match for you</span>}
              <small>{j.category_name} · {j.experience_level} · by{" "}
                <button className="link" onClick={async (e) => { e.stopPropagation();
                  try { setClientProfile(await api(`/talent/${j.client}/`)); }
                  catch (err) { showToast(err.message); } }}>{j.client_name}</button></small>
              <div className="chips small">{j.skill_names.map((s) => <span key={s} className="chip">{s}</span>)}</div></div>
            <div className="job-side"><strong>{money(j.budget)}</strong>
              <div className="row">
                <button className="btn outline" onClick={(e) => contactClient(j, e)}>Message client</button>
                <button className="btn primary" onClick={(e) => expressInterest(j, e)}>I'm interested</button>
                <button className={j.is_saved ? "save-btn saved" : "save-btn"} onClick={(e) => toggleSave(j, e)}
                  title={j.is_saved ? "Remove from saved" : "Save job"}>{j.is_saved ? "♥" : "♡"}</button>
              </div></div>
          </div>))}</div>}
      <TalentProfileModal profile={clientProfile} onClose={() => setClientProfile(null)}
        onMessage={() => setClientProfile(null)} />
    </div>
  );
}

function Services({ user, go, showToast }) {
  const [services, setServices] = useState([]);
  const [q, setQ] = useState("");
  const [form, setForm] = useState({ title: "", category: "Web Development", description: "",
    basic: "", standard: "", premium: "" });
  const load = () => api(`/services/?q=${encodeURIComponent(q)}`).then(setServices).catch(() => {});
  useEffect(() => { load(); }, []);
  const order = async (svc, tier) => {
    const requirements = await askText(`Order "${svc.title}" (${tier.name}, $${tier.price})`, "");
    if (requirements === null) return;
    try {
      const job = await api(`/services/${svc.id}/order/`,
        { method: "POST", body: { tier: tier.name, requirements } });
      showToast("Order placed. Work has started and the money is kept safe.");
      go("workspace", job.id);
    } catch (e) { showToast(e.message); }
  };
  const publish = async () => {
    const tiers = [["Basic", form.basic, 5, 2], ["Standard", form.standard, 7, 3],
                   ["Premium", form.premium, 12, 5]]
      .filter(([, price]) => price)
      .map(([name, price, days, revisions]) => ({ name, price: Number(price), days, revisions,
        features: [`${days}-day delivery`, `${revisions} revisions`, "Source files"] }));
    try {
      await api("/services/", { method: "POST", body: { title: form.title,
        category: form.category, description: form.description, tiers } });
      setForm({ title: "", category: "Web Development", description: "", basic: "", standard: "", premium: "" });
      showToast("Service package published."); load();
    } catch (e) { showToast(e.message); }
  };
  return (
    <div>
      <div className="page-head"><div><h1>Service packages</h1>
        <p className="muted">Fixed-price services with Basic, Standard and Premium tiers. Order in one click, the safe payment protects both sides.</p></div></div>
      <div className="filter-bar">
        <input className="search" value={q} onChange={(e) => setQ(e.target.value)}
          placeholder="Search services..." onKeyDown={(e) => e.key === "Enter" && load()} />
        <button className="btn primary" onClick={load}>Search</button>
      </div>
      <div className="candidate-grid">
        {services.map((svc) => (
          <div key={svc.id} className="candidate service-full">
            <small className="muted">{svc.category_name} · {svc.orders_count} orders</small>
            <h3>{svc.title}</h3>
            <div className="candidate-head"><Avatar name={svc.freelancer_name} size={36} />
              <div><strong>{svc.freelancer_name}</strong>
                <small>{svc.freelancer_level}{svc.freelancer_rating ? ` · ★ ${svc.freelancer_rating}` : ""}</small></div></div>
            <p className="muted">{svc.description}</p>
            <div className="tier-grid">
              {svc.tiers.map((tier) => (
                <div key={tier.name} className={`tier ${tier.name === "Standard" ? "tier-hot" : ""}`}>
                  <strong>{tier.name}</strong><span className="tier-price">{money(tier.price)}</span>
                  <small>{tier.days} days · {tier.revisions} revisions</small>
                  {(tier.features || []).map((f) => <small key={f}>✓ {f}</small>)}
                  {user.role === "CLIENT"
                    ? <button className="btn primary full" onClick={() => order(svc, tier)}>Order</button>
                    : <small className="muted">Clients can order this</small>}
                </div>
              ))}
            </div>
          </div>
        ))}
        {services.length === 0 && <div className="card empty">No services yet.</div>}
      </div>
      {user.role === "FREELANCER" && (
        <div className="card form-card"><h3>Publish your service package</h3>
          <label>Title<input value={form.title} placeholder="I will build a fast React website"
            onChange={(e) => setForm({ ...form, title: e.target.value })} /></label>
          <label>Category<select value={form.category}
            onChange={(e) => setForm({ ...form, category: e.target.value })}>
            {["Web Development", "Mobile App", "UI/UX Design", "Data & AI", "Writing", "Marketing", "Video & Animation"]
              .map((c) => <option key={c}>{c}</option>)}</select></label>
          <label>Description<textarea rows="3" value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })} /></label>
          <div className="form-grid">
            <label>Basic price $<input type="number" value={form.basic}
              onChange={(e) => setForm({ ...form, basic: e.target.value })} /></label>
            <label>Standard price $<input type="number" value={form.standard}
              onChange={(e) => setForm({ ...form, standard: e.target.value })} /></label>
            <label>Premium price $<input type="number" value={form.premium}
              onChange={(e) => setForm({ ...form, premium: e.target.value })} /></label>
          </div>
          <button className="btn primary" onClick={publish}>Publish package</button>
        </div>
      )}
    </div>
  );
}

function Talent({ showToast }) {
  const [people, setPeople] = useState([]);
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("rating");
  const [rising, setRising] = useState(false);
  const [maxRate, setMaxRate] = useState("");
  const [profile, setProfile] = useState(null);
  const load = () => {
    const params = new URLSearchParams({ q, sort });
    if (rising) params.set("rising", "1");
    if (maxRate) params.set("max_rate", maxRate);
    api(`/talent/?${params}`).then(setPeople).catch(() => {});
  };
  useEffect(() => { load(); }, [sort, rising]);
  const openProfile = async (person) => {
    try { setProfile(await api(`/talent/${person.id}/`)); }
    catch (e) { showToast(e.message); }
  };
  const message = async (person) => {
    const content = await askText(`Message to ${person.name}`);
    if (!content) return;
    try { await api("/messages/", { method: "POST", body: { recipient: person.id, content } }); showToast("Message sent."); }
    catch (e) { showToast(e.message); }
  };
  return (
    <div>
      <div className="page-head"><div><h1>Find talent</h1><p className="muted">Search by name, headline or skill.</p></div></div>
      <div className="filter-bar">
        <input className="search" value={q} onChange={(e) => setQ(e.target.value)}
          placeholder="Search React, Figma, Python..." onKeyDown={(e) => e.key === "Enter" && load()} />
        <select value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="rating">Top rated</option>
          <option value="jobs">Most jobs done</option>
          <option value="rate_low">Rate: low to high</option>
          <option value="new">Newest members</option>
        </select>
        <input className="rate-input" type="number" value={maxRate} placeholder="Max $/hr"
          onChange={(e) => setMaxRate(e.target.value)} onKeyDown={(e) => e.key === "Enter" && load()} />
        <button className={rising ? "chip active" : "chip"} onClick={() => setRising(!rising)}>Rising Talent only</button>
        <button className="btn primary" onClick={load}>Search</button>
      </div>
      {people.length === 0 && <div className="card empty">No freelancers match those filters yet.</div>}
      <div className="candidate-grid">
        {people.map((p) => (
          <div key={p.id} className="candidate">
            <div className="candidate-head"><Avatar name={p.name} />
              <div><strong>{p.name}</strong><small>{p.headline}</small></div></div>
            <div className="candidate-meta">
              <span>{p.rating ? `★ ${p.rating}` : "New"}</span><span>{money(p.hourly_rate)}/hr</span>
              <span>{p.completed_jobs} jobs done</span>
              <span className="level-badge">{p.level}</span>
              <span title="Success Score">⬢ {p.success_score}%</span>
              {p.is_available && <span className="online">Available now</span>}
              {p.identity_verified && <span title="Identity verified">🪪 ID</span>}
              <Presence person={p} /></div>
            <div className="chips small">{p.skills.map((s) => <span key={s.name} className="chip">{s.name}{s.verified ? " ✓" : ""}</span>)}</div>
            <div className="row"><button className="btn outline" onClick={() => openProfile(p)}>View profile</button>
              <button className="btn primary" onClick={() => message(p)}>Message</button></div>
          </div>
        ))}
      </div>
      <TalentProfileModal profile={profile} onClose={() => setProfile(null)}
        onMessage={(p) => { setProfile(null); message(p); }} />
    </div>
  );
}

function TalentProfileModal({ profile, onClose, onMessage }) {
  useEffect(() => {
    const handler = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onClose]);
  if (!profile) return null;
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose}>✕</button>
        <div className="candidate-head"><Avatar name={profile.name} size={64} />
          <div><strong className="modal-name">{profile.name}</strong><small>{profile.headline}</small>
            <small>{profile.location} · {money(profile.hourly_rate)}/hr · {profile.completed_jobs} jobs completed
              {profile.rating ? ` · ★ ${profile.rating}` : " · New on FlexFlow"}
              {profile.rising_talent ? " · Rising Talent" : ""}</small></div></div>
        <div className="candidate-meta">
          <span className="level-badge">{profile.level}</span>
          <span>Success Score {profile.success_score}%</span>
          {profile.is_available && <span className="online">Available now</span>}
          {profile.identity_verified && <span>🪪 Identity verified</span>}
          {profile.payment_verified && <span>💳 Payment verified</span>}
          <Presence person={profile} />
        </div>
        {profile.bio && <p className="modal-bio">{profile.bio}</p>}
        {profile.faq && <div className="submission"><strong>FAQ</strong><p>{profile.faq}</p></div>}
        {profile.video_intro_url && (
          <p><a className="btn outline" href={profile.video_intro_url} target="_blank" rel="noreferrer">▶ Watch video intro</a></p>)}
        <div className="chips small">{profile.skills.map((s) => <span key={s.name} className="chip">{s.name} · Lv{s.level}{s.verified ? " · ✓ Verified" : ""}</span>)}</div>
        <h3>Portfolio</h3>
        {profile.portfolio.length === 0 && <p className="muted">No portfolio items yet.</p>}
        {profile.portfolio.map((item) => (
          <div key={item.id} className="submission"><strong>{item.title}</strong><p>{item.description}</p>
            <div className="chips small">{(item.tags || []).map((t) => <span key={t} className="chip">{t}</span>)}</div></div>
        ))}
        <h3>Reviews</h3>
        {profile.reviews.length === 0 && <p className="muted">No reviews yet. New talent is judged on skill and evidence.</p>}
        {profile.reviews.map((r) => (
          <div key={r.id} className="submission"><Stars value={r.rating} /><p>{r.comment}</p>
            <small>by {r.reviewer_name}</small></div>
        ))}
        <div className="row">
          <button className="btn primary" onClick={() => onMessage(profile)}>Message {profile.name.split(" ")[0]}</button>
          {profile.role === "FREELANCER" && (
            <button className="btn outline" onClick={async () => {
              const slot = await askModal({ title: "Pick consultation date and time", type: "datetime", confirmText: "Book" });
              if (!slot) return;
              try { const b = await api("/consultations/", { method: "POST",
                body: { freelancer: profile.id, minutes: 30, slot: new Date(slot).toISOString() } });
                await askModal({ title: `Booked 30 minutes for $${b.price}`, label: `Demo meeting link: ${b.meeting_link}`, type: "confirm", confirmText: "Done" }); }
              catch (e) { await askModal({ title: e.message, type: "confirm", confirmText: "OK" }); }
            }}>Book 30-min consultation</button>)}
        </div>
        <div className="row small-actions">
          <button className="link" onClick={async () => {
            try { const r = await api("/talent-pool/", { method: "POST",
              body: { freelancer: profile.id } });
              await askModal({ title: r.saved ? "Saved to your talent pool." : "Removed from talent pool.", type: "confirm", confirmText: "Done" }); }
            catch (e) { await askModal({ title: e.message, type: "confirm", confirmText: "OK" }); }
          }}>♥ Talent pool</button>
          <button className="link" onClick={async () => {
            const reason = await askText("Why are you reporting this user?");
            if (!reason) return;
            try { const r = await api(`/users/${profile.id}/report/`, { method: "POST", body: { reason } });
              await askModal({ title: r.message, type: "confirm", confirmText: "Done" }); } catch (e) { await askModal({ title: e.message, type: "confirm", confirmText: "OK" }); }
          }}>Report</button>
          <button className="link" onClick={async () => {
            try { const r = await api(`/users/${profile.id}/block/`, { method: "POST" });
              await askModal({ title: r.blocked ? "User blocked." : "User unblocked.", type: "confirm", confirmText: "Done" }); onClose(); }
            catch (e) { await askModal({ title: e.message, type: "confirm", confirmText: "OK" }); }
          }}>Block / Unblock</button>
        </div>
      </div>
    </div>
  );
}

/* --------------------------------------------------------------- messages */
function Messages({ user, showToast }) {
  const [all, setAll] = useState([]);
  const [partner, setPartner] = useState(null);
  const [thread, setThread] = useState([]);
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");
  const [showGuide, setShowGuide] = useState(false);
  const [replyTo, setReplyTo] = useState(null);
  const [partnerTyping, setPartnerTyping] = useState(false);
  const [recording, setRecording] = useState(false);
  const threadRef = React.useRef(null);
  const recorderRef = React.useRef(null);
  const loadAll = () => api("/messages/").then(setAll).catch(() => {});
  useEffect(() => { loadAll(); const t = setInterval(loadAll, 4000); return () => clearInterval(t); }, []);
  useEffect(() => {
    if (!partner) return;
    const tick = async () => {
      try {
        setThread(await api(`/messages/?partner=${partner.id}`));
        const t = await api(`/typing/?partner=${partner.id}`);
        setPartnerTyping(t.typing);
      } catch {}
    };
    tick();
    const t = setInterval(tick, 3000);
    return () => clearInterval(t);
  }, [partner]);
  useEffect(() => {
    if (threadRef.current) threadRef.current.scrollTop = threadRef.current.scrollHeight;
  }, [thread, partnerTyping]);
  const partners = [...new Map(all.map((m) => {
    const other = m.sender === user.id ? m.recipient : m.sender;
    const name = m.sender === user.id ? (m.recipient_name || `User ${other}`) : m.sender_name;
    return [other, { id: other, name }];
  })).values()].filter((p) => p.name.toLowerCase().includes(search.toLowerCase()));
  const unreadFor = (id) => all.filter((m) => m.sender === id && !m.is_read).length;
  const lastFor = (id) => [...all].reverse().find((m) => m.sender === id || m.recipient === id);
  const open = async (p) => { setPartner(p); setReplyTo(null); setThread(await api(`/messages/?partner=${p.id}`)); loadAll(); };
  const refresh = async () => { if (partner) setThread(await api(`/messages/?partner=${partner.id}`)); loadAll(); };
  const send = async (file) => {
    if ((!text.trim() && !file) || !partner) return;
    try {
      if (file) {
        const form = new FormData();
        form.append("recipient", partner.id);
        form.append("content", text);
        form.append("attachment", file);
        if (replyTo) form.append("reply_to", replyTo.id);
        await api("/messages/", { method: "POST", form });
      } else {
        await api("/messages/", { method: "POST",
          body: { recipient: partner.id, content: text, reply_to: replyTo?.id } });
      }
      setText(""); setReplyTo(null); refresh();
    } catch (e) { showToast(e.message); }
  };
  const editMsg = async (m) => {
    const next = await askText("Edit your message", m.content);
    if (!next || !next.trim()) return;
    try { await api(`/messages/${m.id}/`, { method: "PATCH", body: { content: next } }); refresh(); }
    catch (e) { showToast(e.message); }
  };
  const deleteMsg = async (m) => {
    if (!(await askModal({ title: "Delete this message for everyone?", type: "confirm", confirmText: "Delete", danger: true }))) return;
    try { await api(`/messages/${m.id}/`, { method: "DELETE" }); refresh(); }
    catch (e) { showToast(e.message); }
  };
  const toggleVoice = async () => {
    if (recording) { recorderRef.current?.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      const chunks = [];
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        const blob = new Blob(chunks, { type: "audio/webm" });
        send(new File([blob], "voice-note.webm", { type: "audio/webm" }));
      };
      recorderRef.current = rec; rec.start(); setRecording(true);
    } catch { showToast("Microphone permission is needed for voice notes."); }
  };
  const byId = Object.fromEntries(thread.map((m) => [m.id, m]));
  let lastDay = "";
  return (
    <div>
      <div className="page-head"><div><h1>Messages</h1><p className="muted">Real-time chat — text, photos, files and voice notes.</p></div></div>
      <div className="two-col messages-layout">
        <div className="card">
          <input placeholder="Search conversations…" value={search}
            onChange={(e) => setSearch(e.target.value)} style={{ marginBottom: 10 }} />
          {partners.length === 0 && <p className="muted">No conversations yet. Message someone from Find talent or a job post.</p>}
          {partners.map((p) => {
            const last = lastFor(p.id);
            const unread = unreadFor(p.id);
            return (
            <button key={p.id} className={partner?.id === p.id ? "partner active" : "partner"} onClick={() => open(p)}>
              <Avatar name={p.name} size={36} />
              <span className="partner-main"><strong>{p.name}</strong>
                <small className="muted">{last?.is_deleted ? "Message deleted"
                  : (last?.content || (last?.attachment ? "📎 Attachment" : "")).slice(0, 42)}</small></span>
              {unread > 0 && <span className="unread-badge">{unread}</span>}
              {(() => { const m = all.find((x) => x.sender === p.id); return m?.sender_online
                ? <span className="online">● Online</span>
                : <small className="muted">{timeAgo(m?.sender_last_seen)}</small>; })()}
            </button>); })}
        </div>
        <div className="card thread">
          {!partner && <p className="muted">Select a conversation.</p>}
          {partner && <div className="chat-head"><Avatar name={partner.name} size={34} />
            <strong>{partner.name}</strong>
            {(() => { const m = all.find((x) => x.sender === partner.id); return m?.sender_online
              ? <span className="online">● Online now</span>
              : <small className="muted">{timeAgo(m?.sender_last_seen)}</small>; })()}</div>}
          <div className="thread-scroll" ref={threadRef}>
          {thread.map((m) => {
            const day = new Date(m.created_at).toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
            const sep = day !== lastDay ? <p key={`d${m.id}`} className="day-sep">{day}</p> : null;
            lastDay = day;
            const quoted = m.reply_to ? byId[m.reply_to] : null;
            const att = m.attachment;
            const isImg = att && /\.(png|jpe?g|gif|webp)$/i.test(att);
            const isAudio = att && /\.(webm|mp3|wav|ogg|m4a)$/i.test(att);
            return (<React.Fragment key={m.id}>{sep}
            <div className={m.sender === user.id ? "bubble mine" : "bubble"}>
              {quoted && <p className="quote">↩ {(quoted.content || "📎 Attachment").slice(0, 80)}</p>}
              {m.is_deleted ? <p className="muted"><em>This message was deleted</em></p> : <>
                {isImg && <img className="chat-img" src={att} alt="attachment" />}
                {isAudio && <audio controls src={att} style={{ maxWidth: "100%" }} />}
                {att && !isImg && !isAudio && <p><a href={att} target="_blank" rel="noreferrer">📎 Download attachment</a></p>}
                {m.content && <p>{m.content}</p>}
              </>}
              <small>{new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                {m.is_edited && !m.is_deleted ? " · edited" : ""}
                {m.sender === user.id && !m.is_deleted ? (m.is_read ? " · ✓✓ Read" : " · ✓ Sent") : ""}</small>
              {!m.is_deleted && <span className="msg-actions">
                <button title="Reply" onClick={() => setReplyTo(m)}>↩</button>
                {m.sender === user.id && <button title="Edit" onClick={() => editMsg(m)}>✎</button>}
                {m.sender === user.id && <button title="Delete" onClick={() => deleteMsg(m)}>🗑</button>}
              </span>}
            </div></React.Fragment>); })}
          {partnerTyping && <p className="typing">{partner.name} is typing…</p>}
          </div>
          {partner && replyTo && <div className="reply-bar">
            <span>↩ Replying to: {(replyTo.content || "📎 Attachment").slice(0, 60)}</span>
            <button className="ghost" onClick={() => setReplyTo(null)}>✕</button></div>}
          {partner && <div className="emoji-row">
            {["😊","👍","🙏","🎉","❤️","😄","🤝","✅","🔥","💯"].map((e) =>
              <button key={e} onClick={() => setText(text + e)}>{e}</button>)}
          </div>}
          {partner && <div className="row chat-composer">
            <label className="btn outline attach-btn" title="Send photo or file">📎
              <input type="file" hidden accept="image/*,.pdf,.zip,.doc,.docx,.txt"
                onChange={(e) => { if (e.target.files[0]) send(e.target.files[0]); e.target.value = ""; }} /></label>
            <button className={recording ? "btn danger" : "btn outline"} title="Voice note"
              onClick={toggleVoice}>{recording ? "⏹ Stop" : "🎙"}</button>
            <input placeholder="Type a message… (Enter to send)" value={text}
              onChange={(e) => { setText(e.target.value);
                api("/typing/", { method: "POST", body: { partner: partner.id } }).catch(() => {}); }}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
            <button className="btn" onClick={() => send()}>Send</button>
          </div>}
        </div>
      </div>
    </div>
  );
}


function Profile({ user, setUser, showToast }) {
  const [form, setForm] = useState({
    name: user.name, headline: user.headline || "", bio: user.bio || "",
    location: user.location || "", hourly_rate: user.hourly_rate || "",
    skills: user.skills.map((s) => s.name).join(", "),
    is_available: user.is_available, video_intro_url: user.video_intro_url || "",
    consultation_rate: user.consultation_rate || "",
    queue_limit: user.queue_limit || 5, min_budget: user.min_budget || "",
    vacation_mode: user.vacation_mode, faq: user.faq || "",
  });
  const [item, setItem] = useState({ title: "", description: "", link: "", tags: "" });
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const [quiz, setQuiz] = useState(null);
  const [lightbox, setLightbox] = useState(null);
  const suggestions = [
    !form.headline && "Add a headline so clients know your specialty",
    !form.bio && "Write a short bio about your experience",
    !form.skills && "List your skills for better matching",
    user.portfolio.length === 0 && "Add portfolio work to earn evidence points",
    user.skills.some((sk) => !sk.verified) && "Verify a skill with a short quiz to earn a ✓ badge",
  ].filter(Boolean);
  const completeness = Math.round(100 * [
    form.name, form.headline, form.bio, form.location, form.hourly_rate, form.skills,
    user.portfolio.length > 0 ? "yes" : "",
  ].filter(Boolean).length / 7);
  const changePassword = async () => {
    try {
      await api("/auth/change-password/", { method: "POST", body: pw });
      setPw({ current_password: "", new_password: "" });
      showToast("Password changed.");
    } catch (e) { showToast(e.message); }
  };
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const save = async () => {
    try {
      const updated = await api("/me/", { method: "PATCH", body: {
        ...form, hourly_rate: form.hourly_rate || 0,
        skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
      }});
      setUser(updated); showToast("Profile saved.");
    } catch (e) { showToast(e.message); }
  };
  const addItem = async () => {
    try {
      await api("/portfolio/", { method: "POST", body: { ...item, tags: item.tags.split(",").map((s) => s.trim()).filter(Boolean) } });
      setItem({ title: "", description: "", link: "", tags: "" });
      setUser(await api("/me/")); showToast("Portfolio item added.");
    } catch (e) { showToast(e.message); }
  };
  return (
    <div>
      <div className="page-head"><div><h1>Profile</h1>
        <p className="muted">A complete profile improves your match quality.</p></div></div>
      <div className="two-col">
        <div className="card form-card">
          <div className="candidate-head"><Avatar name={user.name} size={56} />
            <div><strong>{user.name}</strong><small>@{user.username} · {user.role}</small>
              <small>{user.rating ? `★ ${user.rating} · ` : ""}{user.completed_jobs} jobs completed · {user.points}/10 points</small></div></div>
          <label>Full name<input value={form.name} onChange={set("name")} /></label>
          <label>Headline<input value={form.headline} onChange={set("headline")} placeholder="React developer" /></label>
          <label>Bio<textarea rows="4" value={form.bio} onChange={set("bio")} /></label>
          <div className="form-grid">
            <label>Location<input value={form.location} onChange={set("location")} /></label>
            <label>Hourly rate (USD)<input type="number" value={form.hourly_rate} onChange={set("hourly_rate")} /></label>
          </div>
          <label>Skills (comma separated)<input value={form.skills} onChange={set("skills")} /></label>
          <label>Video intro link<input value={form.video_intro_url} onChange={set("video_intro_url")}
            placeholder="https://youtube.com/..." /></label>
          <div className="form-grid">
            <label>Consultation rate $/hr<input type="number" value={form.consultation_rate}
              onChange={set("consultation_rate")} /></label>
            <label className="check-label"><input type="checkbox" checked={form.is_available}
              onChange={(e) => setForm({ ...form, is_available: e.target.checked })} />
              Available for new work</label>
          </div>
          <div className="form-grid">
            <label>Max active jobs (queue limit)<input type="number" min="1" max="20"
              value={form.queue_limit} onChange={set("queue_limit")} /></label>
            <label>Minimum job budget $<input type="number" min="0"
              value={form.min_budget} onChange={set("min_budget")} /></label>
            <label className="check-label"><input type="checkbox" checked={form.vacation_mode}
              onChange={(e) => setForm({ ...form, vacation_mode: e.target.checked })} />
              Vacation mode (pause invites)</label>
          </div>
          <label>FAQ for clients<textarea rows="3" value={form.faq} onChange={set("faq")}
            placeholder="Working hours, process, what you need to start..." /></label>
          <div className="row">
            {user.identity_verified
              ? <span className="level-badge">🪪 Identity verified</span>
              : <button className="btn outline" onClick={async () => {
                  try { setUser(await api("/verify-identity/", { method: "POST" }));
                    showToast("Identity verified (demo check)."); }
                  catch (e) { showToast(e.message); }
                }}>Verify identity</button>}
            {user.payment_verified && <span className="level-badge">💳 Payment verified</span>}
            <span className="level-badge">{user.level} · Success {user.success_score}%</span>
          </div>
          <button className="btn primary" onClick={save}>Save profile</button>
          <div className="completeness">
            <div className="match-row"><span>Profile completeness</span><strong>{completeness}%</strong></div>
            <div className="match-bar"><div style={{ width: `${completeness}%` }} /></div>
            <small className="muted">Complete profiles match better and rank higher.</small>
            {suggestions.map((tip) => <p key={tip} className="tip">→ {tip}</p>)}
          </div>
          <h3>Verify your skills</h3>
          <p className="muted">Pass a 3-question quiz (70%+) to earn a ✓ Verified badge.</p>
          <div className="chips">
            {user.skills.map((sk) => (
              <button key={sk.name} className="chip" disabled={sk.verified}
                onClick={() => setQuiz({ skill: sk.name, step: 0, answers: [] })}>
                {sk.name}{sk.verified ? " ✓" : " · Take quiz"}</button>
            ))}
          </div>
          <h3>Change password</h3>
          <label>Current password<input type="password" value={pw.current_password}
            onChange={(e) => setPw({ ...pw, current_password: e.target.value })} /></label>
          <label>New password<input type="password" value={pw.new_password}
            onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></label>
          <button className="btn outline" onClick={changePassword}>Change password</button>
        </div>
        <div>
          <div className="card form-card"><h3>Add portfolio work</h3>
            <label>Title<input value={item.title} onChange={(e) => setItem({ ...item, title: e.target.value })} /></label>
            <label>Description<textarea rows="3" value={item.description} onChange={(e) => setItem({ ...item, description: e.target.value })} /></label>
            <label>Link<input value={item.link} onChange={(e) => setItem({ ...item, link: e.target.value })} placeholder="https://..." /></label>
            <label>Tags<input value={item.tags} onChange={(e) => setItem({ ...item, tags: e.target.value })} placeholder="React, UI" /></label>
            <button className="btn outline" onClick={addItem}>Add to portfolio</button></div>
          <div className="card"><h3>Your portfolio</h3>
            {user.portfolio.length === 0 && <p className="muted">No portfolio items yet. Portfolio evidence improves your match score.</p>}
            {user.portfolio.map((p) => (
              <div key={p.id} className="submission clickable" onClick={() => setLightbox(p)}>
                <strong>{p.title}</strong><p>{p.description}</p>
                <div className="chips small">{(p.tags || []).map((t) => <span key={t} className="chip">{t}</span>)}</div></div>
            ))}</div>
        </div>
      </div>
      <SkillQuizModal quiz={quiz} setQuiz={setQuiz} showToast={showToast}
        refresh={async () => setUser(await api("/me/"))} />
      {lightbox && (
        <div className="modal-backdrop" onClick={() => setLightbox(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <button className="modal-close" onClick={() => setLightbox(null)}>✕</button>
            <h2>{lightbox.title}</h2><p className="modal-bio">{lightbox.description}</p>
            <div className="chips small">{(lightbox.tags || []).map((t) => <span key={t} className="chip">{t}</span>)}</div>
            {lightbox.link && <a className="btn primary" href={lightbox.link} target="_blank" rel="noreferrer">Open project</a>}
          </div>
        </div>
      )}
    </div>
  );
}

const QUIZ_BANK = [
  ["What should finished work always include?", ["Clear notes on how to use it", "Only raw files", "No explanation"], 0],
  ["A client asks for a change mid-contract. Best first step?", ["Ignore it", "Confirm scope and timeline in writing", "Start over silently"], 1],
  ["Which habit builds the best rating?", ["Missing deadlines", "Clear updates and on-time delivery", "Never messaging"], 1],
];

function SkillQuizModal({ quiz, setQuiz, showToast, refresh }) {
  if (!quiz) return null;
  const [question, options, answer] = QUIZ_BANK[quiz.step];
  const choose = async (idx) => {
    const answers = [...quiz.answers, idx];
    if (quiz.step < QUIZ_BANK.length - 1) { setQuiz({ ...quiz, step: quiz.step + 1, answers }); return; }
    try {
      const r = await api("/skill-test/", { method: "POST", body: { skill: quiz.skill, answers } });
      showToast(r.passed ? `Passed with ${r.score}%. ${quiz.skill} is now ✓ Verified.` : `Scored ${r.score}%. Try again to earn the badge.`);
      refresh();
    } catch (e) { showToast(e.message); }
    setQuiz(null);
  };
  return (
    <div className="modal-backdrop">
      <div className="modal tour">
        <div className="pill dark-pill">{quiz.skill} quiz · {quiz.step + 1}/{QUIZ_BANK.length}</div>
        <h2>{question}</h2>
        <div className="quiz-options">
          {options.map((opt, i) => <button key={opt} className="btn outline full" onClick={() => choose(i)}>{opt}</button>)}
        </div>
        <button className="btn ghost" onClick={() => setQuiz(null)}>Cancel</button>
      </div>
    </div>
  );
}

/* ----------------------------------------------------------------- wallet */
function WithdrawCard({ showToast }) {
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("bkash");
  const [phone, setPhone] = useState("");
  const fee = amount ? Math.max(1, Number(amount) * 0.015) : 0;
  return (
    <div className="card form-card"><h3>Withdraw to bKash / Nagad / Rocket</h3>
      <p className="muted">Fee 1.5% (minimum $1), shown before you confirm.
        Usually arrives within 1 business day.</p>
      <div className="row">
        <input className="rate-input" type="number" placeholder="Amount $" value={amount}
          onChange={(e) => setAmount(e.target.value)} />
        <select value={method} onChange={(e) => setMethod(e.target.value)}>
          <option value="bkash">bKash</option><option value="nagad">Nagad</option>
          <option value="rocket">Rocket</option>
        </select>
        <input className="rate-input" placeholder="01XXXXXXXXX" value={phone}
          onChange={(e) => setPhone(e.target.value)} />
        <span className="muted">Fee ${fee.toFixed(2)} · You receive ${amount || 0}</span>
        <button className="btn primary" onClick={async () => {
          try { const r = await api("/withdraw/", { method: "POST",
            body: { amount, method, phone } });
            showToast(`Withdrawal requested: $${r.amount} (fee $${r.fee}).`); setAmount(""); }
          catch (e) { showToast(e.message); }
        }}>Withdraw</button>
      </div></div>
  );
}

function AnalyticsCard() {
  const [data, setData] = useState(null);
  useEffect(() => { api("/analytics/").then(setData).catch(() => {}); }, []);
  if (!data) return null;
  return (
    <div className="card"><h3>Your numbers</h3>
      <div className="chips">
        <span className="chip">Earned {money(data.total_earned)}</span>
        <span className="chip">Spent {money(data.total_spent)}</span>
        <span className="chip">{data.contracts} paid contracts</span>
        <span className="chip">{data.repeat_clients} clients paid you</span>
        <span className="chip">Avg freelancer rate ${data.avg_freelancer_rate}/hr
          {data.your_rate ? ` · yours $${data.your_rate}/hr` : ""}</span>
      </div></div>
  );
}

function Wallet({ user, showToast }) {
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("bkash");
  const [pending, setPending] = useState(null);
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [txns, setTxns] = useState([]);
  useEffect(() => { api("/transactions/").then(setTxns).catch(() => {}); }, []);
  return (
    <div>
      <div className="page-head"><div><h1>Wallet</h1><p className="muted">Money kept safe, paid out, and returned for your work.</p></div></div>
      <div className="stat-grid">
        <div className="stat-card"><small>Wallet balance</small><strong>{money(user.wallet_balance)}</strong></div>
        <div className="stat-card"><small>Transactions</small><strong>{txns.length}</strong></div>
      </div>
      <div className="card form-card"><h3>Add money (demo payment)</h3>
        <p className="muted">This is a demo payment, like bKash, Nagad or card. No real money is used.
          No real money moves. Live mode needs merchant documents.</p>
        <div className="row">
          <input className="rate-input" type="number" placeholder="Amount $" value={amount}
            onChange={(e) => setAmount(e.target.value)} />
          <select value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="bkash">bKash</option><option value="nagad">Nagad</option>
            <option value="rocket">Rocket</option><option value="card">Card</option>
          </select>
          {method !== "card" && <input className="rate-input" placeholder="01XXXXXXXXX"
            value={phone} onChange={(e) => setPhone(e.target.value)} />}
          <button className="btn primary" onClick={async () => {
            try { const intent = await api("/payments/checkout/",
              { method: "POST", body: { amount, method, phone } });
              setPending(intent); showToast("Demo payment started."); }
            catch (e) { showToast(e.message); }
          }}>Start checkout</button>
        </div>
        {pending && (
          <div className="submission"><strong>Gateway checkout · {pending.method}</strong>
            <p>Transaction {pending.tran_id} · {money(pending.amount)} · {pending.status}</p>
            <p className="muted">Demo code sent to {phone || "your number"} — use <strong>123456</strong> (demo only).</p>
            <input className="rate-input" placeholder="OTP" value={otp}
              onChange={(e) => setOtp(e.target.value)} />
            <div className="row">
              <button className="btn primary" onClick={async () => {
                if (otp !== "123456") return showToast("Wrong code. The demo code is 123456.");
                try { await api("/payments/confirm/", { method: "POST",
                  body: { tran_id: pending.tran_id, result: "success" } });
                  setPending(null); showToast("Payment successful. Wallet updated, refresh to see balance."); }
                catch (e) { showToast(e.message); }
              }}>Pay now (demo)</button>
              <button className="btn outline" onClick={async () => {
                await api("/payments/confirm/", { method: "POST",
                  body: { tran_id: pending.tran_id, result: "fail" } });
                setPending(null); showToast("Demo payment failed.");
              }}>Simulate failure</button>
            </div></div>
        )}
      </div>
      <WithdrawCard showToast={showToast} />
      <AnalyticsCard />
      <div className="card"><h3>Where the money went</h3>
        {[["Money kept safe", "ESCROW_HOLD"], ["Paid out", "ESCROW_RELEASE"], ["Money returned", "REFUND"]].map(([label, kind]) => {
          const total = txns.filter((t) => t.kind === kind).reduce((a, t) => a + Number(t.amount), 0);
          return <div key={kind} className="score-bar"><span>{label}</span>
            <div className="match-bar"><div style={{ width: `${Math.min(100, total / 10)}%` }} /></div>
            <strong>{money(total)}</strong></div>;
        })}
      </div>
      <div className="card">
        {txns.length === 0 && <p className="muted">No money records yet. Money is kept safe when work starts and paid when the client approves.</p>}
        {txns.map((t) => (
          <div key={t.id} className="tracker-row">
            <span>{t.kind === "ESCROW_HOLD" ? "🔒 Money kept safe" : t.kind === "ESCROW_RELEASE" ? "✓ Money paid out" : "Refund"}</span>
            <span>Job #{t.job}</span><strong>{money(t.amount)}</strong>
            <small>{new Date(t.created_at).toLocaleString()}</small></div>
        ))}
      </div>
    </div>
  );
}
