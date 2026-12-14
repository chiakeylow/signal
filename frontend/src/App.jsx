import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronLeft,
  CircleAlert,
  Clock3,
  Flame,
  Layers3,
  LoaderCircle,
  Newspaper,
  RefreshCw,
  Rss,
  Search,
  Settings2,
  Sparkles,
  TrendingUp,
  X,
} from "lucide-react";

const API = import.meta.env.VITE_API_BASE_URL || "";
const PERIODS = [
  ["today", "Today"],
  ["24h", "Last 24 hours"],
  ["7d", "Last 7 days"],
  ["all", "All topics"],
];

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      typeof data.detail === "string"
        ? data.detail
        : data.detail?.message
          ? `${data.detail.message} (${data.detail.successful ?? 0} successful, ${data.detail.failed ?? 0} failed, ${data.detail.skipped ?? 0} skipped)`
          : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data;
}

function timeLabel(value) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function scoreBand(score) {
  if (score >= 80) return "very-hot";
  if (score >= 60) return "trending";
  if (score >= 40) return "active";
  return "quiet";
}

function TopicTile({ topic, index, onClick }) {
  const size =
    topic.heat_label === "Very Hot"
      ? "topic-tile-large"
      : topic.heat_label === "Trending"
        ? "topic-tile-medium"
        : "";
  return (
    <button
      className={`topic-tile ${size} ${scoreBand(topic.hotness_score)}`}
      onClick={onClick}
      style={{ "--tile-order": index }}
    >
      <span className="topic-tile-head">
        <span className="topic-score">
          <Flame size={13} />
          {Math.round(topic.hotness_score)} · {topic.heat_label}
        </span>
        <span>
          {topic.trend === "Rising" ? (
            <TrendingUp size={14} />
          ) : topic.trend === "Cooling" ? (
            <ArrowDownRight size={14} />
          ) : (
            "–"
          )}{" "}
          {topic.trend}
        </span>
      </span>
      <b>{topic.name}</b>
      <small>
        {topic.article_count}{" "}
        {topic.article_count === 1 ? "article" : "articles"} ·{" "}
        {topic.source_count} {topic.source_count === 1 ? "source" : "sources"}
      </small>
      <span className="topic-meter">
        <i style={{ width: `${Math.max(3, topic.hotness_score)}%` }} />
      </span>
    </button>
  );
}

function ArticleRow({ article }) {
  return (
    <article className="article-row">
      <div className="article-row-top">
        <span>{article.source_name || "News source"}</span>
        <span>{timeLabel(article.published_at || article.collected_at)}</span>
        {article.importance_score > 0 && (
          <b className="importance">
            <Flame size={12} />
            {article.importance_score}/10 importance
          </b>
        )}
      </div>
      <h3>{article.title}</h3>
      {(article.summary || article.content) && (
        <p>
          {article.summary ||
            `${article.content.slice(0, 250)}${article.content.length > 250 ? "…" : ""}`}
        </p>
      )}
      {article.why_it_matters && (
        <div className="why-line">
          <Sparkles size={14} />
          {article.why_it_matters}
        </div>
      )}
      <div className="article-row-bottom">
        <span>
          {article.analysis_status === "analyzed"
            ? "AI analyzed"
            : article.analysis_status === "failed"
              ? `Analysis failed${article.analysis_error ? `: ${article.analysis_error}` : ""}`
              : "Analysis pending"}
          {article.relevance_score != null &&
            ` · ${article.relevance_score}% relevant`}
        </span>
        <a href={article.url} target="_blank" rel="noreferrer">
          Read source <ArrowUpRight size={13} />
        </a>
      </div>
    </article>
  );
}

export default function App() {
  const [route, setRoute] = useState(window.location.pathname);
  const [period, setPeriod] = useState("today");
  const [sort, setSort] = useState("latest");
  const [search, setSearch] = useState("");
  const [topics, setTopics] = useState([]);
  const [topicFallback, setTopicFallback] = useState("");
  const [displayPeriod, setDisplayPeriod] = useState("today");
  const [important, setImportant] = useState([]);
  const [articles, setArticles] = useState([]);
  const [detail, setDetail] = useState(null);
  const [briefings, setBriefings] = useState([]);
  const [preferences, setPreferences] = useState([]);
  const [interestDraft, setInterestDraft] = useState([]);
  const [interestInput, setInterestInput] = useState("");
  const [busyAction, setBusyAction] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [selectedBriefing, setSelectedBriefing] = useState(null);

  const navigate = useCallback((next) => {
    window.history.pushState({}, "", next);
    setRoute(next);
    setError("");
    setMessage("");
  }, []);

  useEffect(() => {
    const onPop = () => setRoute(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const isTopic = route.startsWith("/topics/");
  const slug = isTopic
    ? decodeURIComponent(route.slice("/topics/".length).split("/")[0])
    : "";

  const refreshHome = useCallback(async () => {
    setLoading(true);
    try {
      let shownPeriod = period;
      let t = await request(
        `/api/topics?period=${shownPeriod}&search=${encodeURIComponent(search)}`,
      );
      let fallbackMessage = "";
      if (!t.length && period === "today") {
        shownPeriod = "24h";
        t = await request(
          `/api/topics?period=${shownPeriod}&search=${encodeURIComponent(search)}`,
        );
        if (t.length)
          fallbackMessage =
            "No stories have arrived today yet; showing the last 24 hours.";
        else {
          shownPeriod = "7d";
          t = await request(
            `/api/topics?period=${shownPeriod}&search=${encodeURIComponent(search)}`,
          );
          if (t.length)
            fallbackMessage =
              "No stories have arrived today; showing the last 7 days.";
        }
      }
      const [news, a, b, p] = await Promise.all([
        request(`/api/important?period=${shownPeriod}&limit=6`),
        request("/api/articles?limit=100"),
        request("/api/briefings?limit=20"),
        request("/api/preferences"),
      ]);
      setTopics(t);
      setTopicFallback(fallbackMessage);
      setDisplayPeriod(shownPeriod);
      setImportant(news);
      setArticles(a);
      setBriefings(b);
      setPreferences(p.interests || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [period, search]);

  const refreshDetail = useCallback(async () => {
    if (!slug) return;
    setLoading(true);
    try {
      const data = await request(
        `/api/topics/${encodeURIComponent(slug)}?period=${period}&sort=${sort}`,
      );
      setDetail(data);
      setSelectedBriefing(data.briefings?.[0] || null);
    } catch (e) {
      setError(e.message);
      setDetail(null);
    } finally {
      setLoading(false);
    }
  }, [slug, period, sort]);

  useEffect(() => {
    if (isTopic) refreshDetail();
    else refreshHome();
  }, [isTopic, refreshDetail, refreshHome]);
  useEffect(() => {
    if (route === "/interests") {
      setInterestDraft(preferences);
      setInterestInput("");
    }
  }, [route, preferences]);

  async function runAction(name, path, method = "POST") {
    setBusyAction(name);
    setError("");
    setMessage("");
    try {
      const result = await request(path, { method });
      if (name === "collect") {
        const counts = result.analysis || {};
        const summary = `Collected ${result.inserted} new stories; analysis: ${counts.successful || 0} successful, ${counts.failed || 0} failed, ${counts.skipped || 0} skipped.`;
        if (result.analysis_error)
          setError(`${summary} ${result.analysis_error}`);
        else if (counts.failed)
          setError(
            `${summary} ${counts.results?.find((item) => item.status === "error")?.error || "Check failed articles in All News."}`,
          );
        else setMessage(summary);
      } else if (name === "analyze") {
        const failure = (result.results || []).find(
          (item) => item.status === "error",
        );
        const summary = `Analysis complete: ${result.successful ?? 0} successful, ${result.failed ?? 0} failed, ${result.skipped ?? 0} skipped.`;
        if (result.failed)
          setError(
            `${summary}${failure ? ` First failure: ${failure.error}` : ""}`,
          );
        else setMessage(summary);
      } else if (name === "brief") {
        await refreshDetail();
        setSelectedBriefing({
          ...result,
          content_json: JSON.stringify(result.content),
        });
        setMessage("Topic briefing created and saved to history.");
      } else {
        setSelectedBriefing(result);
        setMessage("Daily briefing generated.");
      }
      if (name === "collect" || name === "analyze") {
        if (isTopic) await refreshDetail();
        else await refreshHome();
      }
      if (name === "generate")
        setBriefings(await request("/api/briefings?limit=20"));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyAction("");
    }
  }

  function addInterest(event) {
    event.preventDefault();
    const interest = interestInput.trim();
    if (!interest) return;
    if (
      interestDraft.some(
        (item) => item.toLocaleLowerCase() === interest.toLocaleLowerCase(),
      )
    ) {
      setError("That topic is already in your follow list.");
      return;
    }
    if (interestDraft.length >= 30) {
      setError("You can follow up to 30 topics.");
      return;
    }
    setInterestDraft((items) => [...items, interest]);
    setInterestInput("");
    setError("");
  }

  async function saveInterests() {
    try {
      const result = await request("/api/preferences", {
        method: "PUT",
        body: JSON.stringify({ interests: interestDraft }),
      });
      setPreferences(result.interests);
      setMessage("Interests updated. New analysis will use this profile.");
    } catch (e) {
      setError(e.message);
    }
  }

  const nav = [
    ["/", <Flame size={17} />, "Hot Topics"],
    ["/news", <Newspaper size={17} />, "All News"],
    ["/briefings", <BookOpen size={17} />, "Briefings"],
    ["/interests", <Settings2 size={17} />, "Interests"],
  ];
  const isBriefings = route === "/briefings";
  const isNews = route === "/news";
  const isInterests = route === "/interests";

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <button className="brand" onClick={() => navigate("/")}>
          <span className="brand-mark">
            <Activity size={19} />
          </span>
          <span>
            <b>SIGNAL</b>
            <small>TOPIC INTELLIGENCE</small>
          </span>
        </button>
        <div className="side-label">DISCOVER</div>
        <nav>
          {nav.map(([path, icon, label]) => (
            <button
              key={path}
              className={`nav-item ${route === path || (path === "/" && isTopic) ? "active" : ""}`}
              onClick={() => navigate(path)}
            >
              {icon}
              {label}
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="live-dot" />
          Topic signals from your feeds
        </div>
        <div className="sidebar-bottom">
          <div className="avatar">S</div>
          <div>
            <b>Personal workspace</b>
            <small>News intelligence</small>
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <div className="eyebrow">
              SIGNAL /{" "}
              {isTopic
                ? "TOPIC EXPLORER"
                : isBriefings
                  ? "YOUR REPORTS"
                  : isNews
                    ? "NEWS LIBRARY"
                    : "TODAY'S INTELLIGENCE"}
            </div>
            <h1>
              {isTopic
                ? detail?.topic?.name || "Topic overview"
                : isBriefings
                  ? "Briefings"
                  : isNews
                    ? "All news"
                    : isInterests
                      ? "Your interests"
                      : "Hot Topics"}
            </h1>
          </div>
          <button
            className="icon-button"
            onClick={() => (isTopic ? refreshDetail() : refreshHome())}
            title="Refresh"
          >
            <RefreshCw size={16} />
          </button>
        </header>

        {(message || error) && (
          <div className={`notice ${error ? "error" : "success"}`}>
            {error ? <CircleAlert size={16} /> : <Check size={16} />}
            <span>{error || message}</span>
          </div>
        )}

        {isTopic && (
          <>
            <button className="back-link" onClick={() => navigate("/")}>
              <ChevronLeft size={15} /> All hot topics
            </button>
            {loading && (
              <div className="loading-state">
                <LoaderCircle className="spin" /> Loading topic…
              </div>
            )}
            {!loading && detail && (
              <>
                <section className="topic-overview">
                  <div>
                    <div className="topic-kicker">
                      <span
                        className={`trend-pill ${scoreBand(detail.topic.hotness_score)}`}
                      >
                        {detail.topic.trend}
                      </span>
                      <span>
                        {Math.round(detail.topic.hotness_score)} hotness
                      </span>
                    </div>
                    <p>
                      {detail.topic.description ||
                        `Coverage and developments related to ${detail.topic.name}.`}
                    </p>
                    <div className="overview-meta">
                      <span>
                        <Newspaper size={15} />
                        {detail.topic.article_count} articles
                      </span>
                      <span>
                        <Rss size={15} />
                        {detail.topic.source_count} sources
                      </span>
                    </div>
                  </div>
                  <button
                    className="primary-button"
                    disabled={
                      busyAction === "brief" ||
                      !detail.articles.some(
                        (a) => a.analysis_status === "analyzed",
                      )
                    }
                    onClick={() =>
                      runAction(
                        "brief",
                        `/api/topics/${encodeURIComponent(slug)}/brief?period=${period}`,
                      )
                    }
                  >
                    <Sparkles size={16} />
                    {busyAction === "brief"
                      ? "Preparing briefing…"
                      : "Brief This Topic"}
                  </button>
                </section>
                {!!detail.entities?.length && (
                  <div className="entity-strip">
                    <span>Notable entities</span>
                    {detail.entities.slice(0, 8).map((entity) => (
                      <b key={`${entity.entity_type}-${entity.entity_name}`}>
                        {entity.entity_name}
                      </b>
                    ))}
                  </div>
                )}
                <div className="filter-bar">
                  <label>
                    Coverage period
                    <select
                      value={period}
                      onChange={(e) => setPeriod(e.target.value)}
                    >
                      {PERIODS.map(([v, label]) => (
                        <option value={v} key={v}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Sort by
                    <select
                      value={sort}
                      onChange={(e) => setSort(e.target.value)}
                    >
                      <option value="latest">Latest</option>
                      <option value="important">Most important</option>
                      <option value="relevant">Most relevant</option>
                    </select>
                  </label>
                </div>
                {selectedBriefing?.content && (
                  <TopicBriefing briefing={selectedBriefing} />
                )}
                {!!detail.briefings?.length && (
                  <section className="history-strip">
                    <b>Briefing history</b>
                    {detail.briefings.map((b) => (
                      <button key={b.id} onClick={() => setSelectedBriefing(b)}>
                        {b.period} · {timeLabel(b.created_at)}
                      </button>
                    ))}
                  </section>
                )}
                <section className="section-heading">
                  <div>
                    <div className="eyebrow">REPORTING ON THIS TOPIC</div>
                    <h2>
                      Related news{" "}
                      <span className="heading-count">
                        {detail.articles.length}
                      </span>
                    </h2>
                  </div>
                  <button
                    className="secondary-button"
                    disabled={
                      busyAction === "analyze" ||
                      !articles.some((a) =>
                        ["pending", "failed"].includes(a.analysis_status),
                      )
                    }
                    onClick={() =>
                      runAction("analyze", "/api/analyze?limit=20")
                    }
                  >
                    <Sparkles size={14} />
                    {busyAction === "analyze"
                      ? "Analyzing…"
                      : "Analyze pending"}
                  </button>
                </section>
                <section className="article-list">
                  {detail.articles.map((a) => (
                    <ArticleRow article={a} key={a.id} />
                  ))}
                  {!detail.articles.length && (
                    <Empty
                      title="No articles in this period"
                      body="Try another time window or return when new coverage arrives."
                    />
                  )}
                </section>
              </>
            )}
          </>
        )}

        {!isTopic && !isBriefings && !isNews && !isInterests && (
          <>
            <section className="dashboard-intro">
              <div>
                <div className="eyebrow">THE SIGNAL TOPIC EXPLORER</div>
                <h2>
                  What’s moving
                  <br />
                  in your world?
                </h2>
                <p>
                  Topics grow with fresh coverage, diverse sources, and
                  important developments.
                </p>
              </div>
              <div className="intro-actions">
                <button
                  className="secondary-button"
                  disabled={busyAction === "collect"}
                  onClick={() => runAction("collect", "/api/collect")}
                >
                  <Rss size={15} />
                  {busyAction === "collect" ? "Collecting…" : "Collect RSS"}
                </button>
                <button
                  className="secondary-button"
                  disabled={busyAction === "analyze"}
                  onClick={() => runAction("analyze", "/api/analyze?limit=20")}
                >
                  <Sparkles size={15} />
                  {busyAction === "analyze" ? "Analyzing…" : "Analyze pending"}
                </button>
              </div>
            </section>
            <section className="section-heading topic-controls">
              <div>
                <div className="eyebrow">LIVE FROM YOUR SOURCES</div>
                <h2>Today's Hot Topics</h2>
              </div>
              <div className="topic-filters">
                <div className="search-box">
                  <Search size={15} />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Find a topic"
                    aria-label="Find a topic"
                  />
                </div>
                <select
                  value={period}
                  onChange={(e) => setPeriod(e.target.value)}
                  aria-label="Topic time window"
                >
                  {PERIODS.map(([v, label]) => (
                    <option value={v} key={v}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
            </section>
            {loading && (
              <div className="loading-state">
                <LoaderCircle className="spin" /> Updating topic signals…
              </div>
            )}
            {!loading && !topics.length && (
              <Empty
                title="No topics to show yet"
                body="Collect your feeds. SIGNAL will create topics from the stories it finds and classify new articles automatically."
                action={
                  <button
                    className="primary-button"
                    onClick={() => runAction("collect", "/api/collect")}
                  >
                    <Rss size={15} />
                    Collect RSS
                  </button>
                }
              />
            )}
            {!loading && topicFallback && (
              <p className="fallback-note">
                <Clock3 size={13} />
                {topicFallback}
              </p>
            )}
            {!loading && !!topics.length && (
              <section className="topic-map">
                {topics.map((topic, i) => (
                  <TopicTile
                    key={topic.id}
                    topic={topic}
                    index={i}
                    onClick={() => {
                      if (displayPeriod !== period) setPeriod(displayPeriod);
                      navigate(`/topics/${encodeURIComponent(topic.slug)}`);
                    }}
                  />
                ))}
              </section>
            )}
            <section className="section-heading developments-heading">
              <div>
                <div className="eyebrow">HIGH SIGNAL STORIES</div>
                <h2>Important Developments</h2>
              </div>
              <button className="text-button" onClick={() => navigate("/news")}>
                All news <ArrowUpRight size={14} />
              </button>
            </section>
            {important.length > 0 ? (
              <section className="developments-list">
                {important.slice(0, 5).map((a) => (
                  <div className="development-row" key={a.id}>
                    <span className="development-score">
                      {a.importance_score || "—"}
                      <small>/10</small>
                    </span>
                    <div>
                      <span className="article-row-top">
                        {a.source_name || "News source"} ·{" "}
                        {timeLabel(a.published_at || a.collected_at)}
                      </span>
                      <h3>{a.title}</h3>
                      <p>
                        {a.summary ||
                          a.why_it_matters ||
                          a.content?.slice(0, 180)}
                      </p>
                      <a href={a.url} target="_blank" rel="noreferrer">
                        Read coverage <ArrowUpRight size={13} />
                      </a>
                    </div>
                  </div>
                ))}
              </section>
            ) : (
              !loading && (
                <p className="muted">
                  Newly classified important stories will appear here.
                </p>
              )
            )}
            <footer>
              SIGNAL · Topic intelligence{" "}
              <span>
                AI summaries may be inaccurate. Check original sources for
                important claims.
              </span>
            </footer>
          </>
        )}

        {isNews && (
          <NewsLibrary
            articles={articles}
            loading={loading}
            onAnalyze={() => runAction("analyze", "/api/analyze?limit=20")}
            busy={busyAction === "analyze"}
          />
        )}
        {isBriefings && (
          <BriefingsPage
            briefings={briefings}
            selected={selectedBriefing}
            setSelected={setSelectedBriefing}
            generate={() => runAction("generate", "/api/briefings/generate")}
            busy={busyAction === "generate"}
          />
        )}
        {isInterests && (
          <section className="preferences-panel">
            <div className="eyebrow">PERSONALIZATION</div>
            <h2>Topics you follow</h2>
            <p>
              Add the subjects you want SIGNAL to track. These guide relevance
              scoring and explain why a development may matter to you.
            </p>
            <form className="interest-entry" onSubmit={addInterest}>
              <input
                value={interestInput}
                onChange={(e) => setInterestInput(e.target.value)}
                placeholder="Type a topic, company, or technology"
                aria-label="Topic to follow"
              />
              <button
                className="secondary-button"
                type="submit"
                disabled={!interestInput.trim() || interestDraft.length >= 30}
              >
                Add topic
              </button>
            </form>
            <div className="interest-pills light-pills">
              {interestDraft.map((item) => (
                <button
                  className="interest-chip"
                  type="button"
                  key={item}
                  onClick={() =>
                    setInterestDraft((items) =>
                      items.filter((value) => value !== item),
                    )
                  }
                  title={`Remove ${item}`}
                >
                  <span>{item}</span>
                  <X size={13} />
                </button>
              ))}
            </div>
            {!interestDraft.length && (
              <p className="empty-interests">
                You are not following any topics yet. Add one above to
                personalize your briefings.
              </p>
            )}
            <div className="interest-actions">
              <small>{interestDraft.length}/30 topics</small>
              <button className="primary-button" onClick={saveInterests}>
                <Settings2 size={15} />
                Save topics
              </button>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

function TopicBriefing({ briefing }) {
  const content =
    briefing.content ||
    (() => {
      try {
        return JSON.parse(briefing.content_json);
      } catch {
        return {};
      }
    })();
  return (
    <section className="topic-briefing">
      <div className="briefing-heading">
        <div>
          <div className="eyebrow">AI TOPIC BRIEFING · {briefing.period}</div>
          <h2>Executive summary</h2>
        </div>
        <span>{timeLabel(briefing.created_at)}</span>
      </div>
      <p className="briefing-summary">{content.executive_summary}</p>
      <BriefingSection
        title="Major Developments"
        items={content.major_developments}
        render={(x) => (
          <>
            <b>{x.headline}</b>
            <p>{x.detail}</p>
            <SourceRefs
              ids={x.source_article_ids}
              sources={content.source_articles}
            />
          </>
        )}
      />
      <BriefingSection
        title="Important Companies and People"
        items={content.important_companies_and_people}
        render={(x) => (
          <span>
            {typeof x === "string"
              ? x
              : `${x.name || x.entity || ""}${x.context ? ` — ${x.context}` : ""}`}
          </span>
        )}
      />
      <BriefingSection
        title="Key Events"
        items={content.key_events}
        render={(x) => (
          <>
            <span>{x.event || x}</span>
            <SourceRefs
              ids={x.source_article_ids}
              sources={content.source_articles}
            />
          </>
        )}
      />
      {content.why_this_matters && (
        <BriefingSection
          title="Why This Topic Matters"
          items={[content.why_this_matters]}
          render={(x) => <span>{x}</span>}
        />
      )}
      <BriefingSection
        title="Opportunities and Risks"
        items={content.opportunities_and_risks}
        render={(x) => (
          <>
            <b>{x.type || "Signal"}</b>
            <p>{x.detail || x}</p>
            <SourceRefs
              ids={x.source_article_ids}
              sources={content.source_articles}
            />
          </>
        )}
      />
      <BriefingSection
        title="What to Watch Next"
        items={content.what_to_watch_next}
        render={(x) => <span>{x}</span>}
      />
      <div className="source-references">
        <b>Source articles</b>
        {(content.source_articles || []).map((s) => (
          <a key={s.article_id} href={s.url} target="_blank" rel="noreferrer">
            [{s.article_id}] {s.title} · {s.source}
            <ArrowUpRight size={12} />
          </a>
        ))}
      </div>
    </section>
  );
}

function SourceRefs({ ids = [], sources = [] }) {
  return (
    <span className="source-refs">
      {(ids || []).map((id) => {
        const source = sources.find((s) => s.article_id === id);
        return source ? (
          <a key={id} href={source.url} target="_blank" rel="noreferrer">
            [{id}] <ArrowUpRight size={11} />
          </a>
        ) : (
          <span key={id}>[{id}]</span>
        );
      })}
    </span>
  );
}

function BriefingSection({ title, items = [], render }) {
  if (!items?.length) return null;
  return (
    <div className="briefing-section">
      <h3>{title}</h3>
      <ul>
        {items.map((item, i) => (
          <li key={i}>{render(item)}</li>
        ))}
      </ul>
    </div>
  );
}

function NewsLibrary({ articles, loading, onAnalyze, busy }) {
  return (
    <>
      <section className="library-toolbar">
        <div>
          <div className="eyebrow">COLLECTED COVERAGE</div>
          <h2>News library</h2>
        </div>
        <button
          className="secondary-button"
          onClick={onAnalyze}
          disabled={busy}
        >
          <Sparkles size={14} />
          {busy ? "Analyzing…" : "Analyze pending"}
        </button>
      </section>
      {loading ? (
        <div className="loading-state">
          <LoaderCircle className="spin" /> Loading articles…
        </div>
      ) : (
        <section className="article-list">
          {articles.map((a) => (
            <ArticleRow article={a} key={a.id} />
          ))}
        </section>
      )}
    </>
  );
}

function BriefingsPage({ briefings, selected, setSelected, generate, busy }) {
  const content =
    selected?.content ||
    (() => {
      try {
        return JSON.parse(selected?.content_json || "{}");
      } catch {
        return {};
      }
    })();
  return (
    <>
      <section className="library-toolbar">
        <div>
          <div className="eyebrow">SAVED DAILY REPORTS</div>
          <h2>Briefings</h2>
        </div>
        <button className="primary-button" onClick={generate} disabled={busy}>
          <BookOpen size={15} />
          {busy ? "Generating…" : "Generate briefing"}
        </button>
      </section>
      <section className="briefings-layout">
        <div className="briefing-history">
          {briefings.map((b) => (
            <button
              className={selected?.id === b.id ? "selected" : ""}
              key={b.id}
              onClick={() => setSelected(b)}
            >
              <b>{b.title}</b>
              <small>
                <Clock3 size={12} />
                {timeLabel(b.created_at)}
              </small>
            </button>
          ))}
          {!briefings.length && (
            <p className="muted">No daily briefings yet.</p>
          )}
        </div>
        {selected && (
          <div className="daily-briefing">
            <div className="eyebrow">DAILY INTELLIGENCE</div>
            <h2>{selected.title}</h2>
            <p>{content.intro}</p>
            {(content.top_stories || []).map((s, i) => (
              <div className="daily-story" key={s.article_id || i}>
                <span>0{i + 1}</span>
                <div>
                  <b>{s.headline}</b>
                  <p>{s.summary}</p>
                  <small>{s.why_it_matters}</small>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  );
}

function Empty({ title, body, action }) {
  return (
    <div className="empty-state">
      <Layers3 size={24} />
      <b>{title}</b>
      <span>{body}</span>
      {action}
    </div>
  );
}
