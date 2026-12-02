import { useEffect, useMemo, useState } from "react";
import { Bookmark, BriefcaseBusiness, ExternalLink, Search, SlidersHorizontal, Radar, RefreshCw, MapPin, Clock3 } from "lucide-react";

type Job = {
  id: string; title: string; company: string; location: string; description: string;
  url: string; source: string; sources?: string[]; posted_at?: string; score: number;
  match_reasons?: string[]; skill_gaps?: string[]; score_breakdown?: Record<string, number>;
  salary?: string; work_arrangement?: string;
};
type Metadata = { updated_at?: string; job_count?: number; sources?: string[]; source_counts?: Record<string, number>; errors?: string[] };

export default function App() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [metadata, setMetadata] = useState<Metadata>({});
  const [query, setQuery] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [onlySaved, setOnlySaved] = useState(false);
  const [saved, setSaved] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem("radar-saved") || "[]") as string[]; }
    catch { return []; }
  });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    Promise.all([
      fetch("./data/jobs.json").then(r => { if (!r.ok) throw new Error("Could not load jobs.json"); return r.json() as Promise<Job[]>; }),
      fetch("./data/metadata.json").then(r => { if (!r.ok) throw new Error("Could not load metadata.json"); return r.json() as Promise<Metadata>; })
    ]).then(([jobData, meta]) => {
      setJobs(Array.isArray(jobData) ? jobData : []);
      setMetadata(meta || {});
    }).catch(err => setLoadError(err instanceof Error ? err.message : "Could not load job data"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { localStorage.setItem("radar-saved", JSON.stringify(saved)); }, [saved]);

  const visible = useMemo(() => jobs
    .filter(j => (j.score || 0) >= minScore)
    .filter(j => !onlySaved || saved.includes(j.id))
    .filter(j => [j.title, j.company, j.location, j.description, j.source, ...(j.sources || [])].join(" ").toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) => (b.score || 0) - (a.score || 0)), [jobs, query, minScore, onlySaved, saved]);

  const toggle = (id: string) => setSaved(s => s.includes(id) ? s.filter(x => x !== id) : [...s, id]);
  const formattedUpdated = metadata.updated_at ? new Date(metadata.updated_at).toLocaleString() : "Not refreshed yet";

  return <main className="shell">
    <header className="top">
      <div className="brand"><span className="logo"><Radar size={22}/></span><div><b>Job Radar</b><small>PERSONAL CAREER INTELLIGENCE</small></div></div>
      <span className="live"><i/> Scheduled refresh · 3× daily</span>
    </header>
    <section className="hero"><div><p className="eyebrow">YOUR NEXT MOVE STARTS HERE</p><h1>Find the role that<br/><em>moves you forward.</em></h1><p className="sub">A curated radar for Senior Backend, Python, AI Backend and Senior SWE opportunities.</p></div><div className="hero-icon"><Radar size={90} strokeWidth={1}/></div></section>
    <section className="stats">
      <div><span>Matching opportunities</span><b>{metadata.job_count ?? jobs.length}</b></div>
      <div><span>Strong matches · 75+</span><b>{jobs.filter(j => j.score >= 75).length}</b></div>
      <div><span>Saved roles</span><b>{saved.length}</b></div>
      <div><span>Last refresh</span><b className="date">{formattedUpdated}</b></div>
    </section>
    <section className="toolbar">
      <div className="search"><Search size={18}/><input placeholder="Search title, company, skills..." value={query} onChange={e => setQuery(e.target.value)}/></div>
      <label className="filter"><SlidersHorizontal size={16}/><select value={minScore} onChange={e => setMinScore(Number(e.target.value))}><option value={0}>All match scores</option><option value={50}>50%+ match</option><option value={75}>75%+ match</option><option value={90}>90%+ match</option></select></label>
      <button className={onlySaved ? "active" : ""} onClick={() => setOnlySaved(!onlySaved)}><Bookmark size={16}/> Saved</button>
    </section>
    <div className="list-head"><div><h2>Recommended roles</h2><p>{visible.length} opportunities sorted by relevance</p></div><span className="muted"><RefreshCw size={14}/> Refreshes at 06:15 · 13:15 · 20:15 ICT</span></div>
    {metadata.sources?.length ? <div className="source-line">Sources active: {metadata.sources.join(" · ")}</div> : null}
    {loadError && <div className="notice error">Job data could not be loaded: {loadError}. Please check the deployment and refresh pipeline.</div>}
    {loading ? <div className="empty"><RefreshCw size={28}/><h3>Loading job opportunities…</h3></div> :
      <section className="jobs">{visible.map(job => <article className="job" key={job.id}>
        <div className="job-main"><div className="job-title"><div className="company-icon"><BriefcaseBusiness size={19}/></div><div><h3>{job.title || "Untitled role"}</h3><p>{job.company || "Company not listed"} <span>·</span> <MapPin size={12}/> {job.location || "Location not specified"}</p></div></div>
          <button className={"save " + (saved.includes(job.id) ? "saved" : "")} aria-label="Save job" onClick={() => toggle(job.id)}><Bookmark size={18} fill={saved.includes(job.id) ? "currentColor" : "none"}/></button></div>
        <div className="job-meta"><span className="source">{job.source}</span>{job.salary && <span>{job.salary}</span>}{job.posted_at && <span><Clock3 size={12}/> {job.posted_at.slice(0, 10)}</span>}<strong className={job.score >= 75 ? "high" : job.score >= 50 ? "mid" : "low"}>{job.score || 0}% match</strong></div>
        {job.match_reasons?.length ? <div className="reasons">{job.match_reasons.map(r => <span key={r}>✓ {r}</span>)}</div> : null}
        <div className="job-bottom"><span className="gaps">{job.skill_gaps?.length ? "Explore gaps: " + job.skill_gaps.slice(0, 4).join(", ") : "Good profile alignment"}</span><a href={job.url} target="_blank" rel="noreferrer">View job <ExternalLink size={14}/></a></div>
      </article>)}</section>}
    {!loading && visible.length === 0 && <div className="empty"><Radar size={34}/><h3>No matching jobs yet</h3><p>Try changing the filters, or wait for the next scheduled refresh.</p></div>}
    <footer>Built for a more focused job search <span>·</span> Data from public job-board feeds. Match scores are relevance estimates, not hiring probabilities.</footer>
  </main>;
}
