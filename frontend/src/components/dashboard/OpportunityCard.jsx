import React from 'react';
import { HelpCircle, Info, TrendingUp } from 'lucide-react';

function ScoreBar({ value }) {
  const pct = Math.min(100, Math.max(0, value ?? 0));
  return (
    <div className="w-full h-1.5" style={{ backgroundColor: 'var(--color-border-light)', borderRadius: '3px' }}>
      <div
        className="h-1.5 transition-all"
        style={{ width: `${pct}%`, backgroundColor: 'var(--color-blue)', borderRadius: '3px' }}
      />
    </div>
  );
}

export default function OpportunityCard({ score, metadata, isLoading }) {
  const provMap = metadata?.provenance_by_domain || {};
  const marketProv = provMap.market || 'unavailable';
  const patentProv = provMap.patent || 'unavailable';

  const subScores = score ? [
    {
      label: 'Clinical Evidence',
      value: score.clinical_score,
      provenance: provMap.clinical || 'real',
      weight: score.category_weights?.clinical,
      explanation: metadata?.total_trials > 0
        ? `${metadata.total_trials} trials identified (${metadata.active_trials_count ?? 0} active, ${metadata.completed_trials_count ?? 0} completed).`
        : 'Limited clinical trial evidence available.',
    },
    {
      label: 'Scientific Literature',
      value: score.research_score,
      provenance: provMap.literature || 'real',
      weight: score.category_weights?.literature,
      explanation: metadata?.total_publications > 0
        ? `${metadata.total_publications.toLocaleString()} publications indexed (${metadata.highly_cited_papers_count ?? 0} highly cited).`
        : 'Sparse scientific publication footprint.',
    },
    {
      label: 'Market Intelligence',
      value: score.market_score,
      provenance: marketProv,
      weight: score.category_weights?.market ?? 0,
      explanation: marketProv === 'real'
        ? (metadata?.global_market_size_usd_mn != null
            ? `Verified market size: $${(metadata.global_market_size_usd_mn >= 1000 ? (metadata.global_market_size_usd_mn / 1000).toFixed(1) + 'B' : metadata.global_market_size_usd_mn + 'M')}.`
            : 'Verified FDA regulatory presence; commercial revenue data unavailable.')
        : 'Estimated / simulated baseline (excluded from score).',
    },
    {
      label: 'Patent Landscape',
      value: score.patent_score,
      provenance: patentProv,
      weight: score.category_weights?.patent ?? 0,
      explanation: metadata?.fto_summary || 'Patent status unverified.',
    },
  ] : null;

  const backendExplanations = score?.score_breakdown?.explanation ?? [];

  return (
    <div
      className="bg-white border p-5 space-y-4"
      style={{ borderColor: 'var(--color-border-light)', boxShadow: 'var(--shadow-card)', borderRadius: '10px' }}
    >
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="space-y-0.5">
          <h2 className="text-sm font-semibold" style={{ color: 'var(--color-text)' }}>
            Opportunity Score
          </h2>
          <p className="text-xs" style={{ color: 'var(--color-text-faint)' }}>
            Deterministic viability score across verified research domains.
          </p>
        </div>
        <TrendingUp className="w-4 h-4 shrink-0 mt-0.5" style={{ color: 'var(--color-blue)' }} />
      </div>

      {/* Primary score */}
      {isLoading ? (
        <div className="space-y-2">
          <div className="h-9 w-28 bg-gray-100 animate-pulse rounded" />
          <div className="h-4 w-44 bg-gray-100 animate-pulse rounded" />
        </div>
      ) : score ? (
        <div className="space-y-1">
          <div className="flex items-end gap-4">
            <div>
              <p className="text-3xl font-semibold tracking-tight tabular-nums" style={{ color: 'var(--color-text)', letterSpacing: '-0.02em' }}>
                {score.overall_score.toFixed(1)}
              </p>
              <p className="text-xs mt-0.5" style={{ color: 'var(--color-text-faint)' }}>Overall Score / 100</p>
            </div>
            <div className="pb-1">
              <span
                className="inline-flex items-center px-2 py-0.5 text-xs font-medium border rounded"
                style={{ backgroundColor: '#f0fdfb', borderColor: 'var(--color-teal-dim)', color: 'var(--color-teal)' }}
              >
                {score.confidence_score.toFixed(0)}% Confidence
              </span>
            </div>
          </div>
          <p className="text-xs font-medium pt-1" style={{ color: 'var(--color-text-muted)' }}>
            {score.data_sources_summary || `Based on ${score.real_sources_count ?? 2} of 4 data sources`}
          </p>
        </div>
      ) : (
        <p className="text-sm" style={{ color: 'var(--color-text-faint)' }}>
          Run a search to compute the opportunity score.
        </p>
      )}

      <div className="border-t" style={{ borderColor: 'var(--color-border-light)' }} />

      {/* Sub-scores */}
      {isLoading ? (
        <div className="space-y-3">
          {[1,2,3,4].map((i) => (
            <div key={i} className="space-y-1.5">
              <div className="h-3 w-40 bg-gray-100 animate-pulse" style={{ borderRadius: '4px' }} />
              <div className="h-1.5 w-full bg-gray-100 animate-pulse" style={{ borderRadius: '3px' }} />
            </div>
          ))}
        </div>
      ) : subScores ? (
        <div className="space-y-4">
          <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--color-text-faint)' }}>
            Domain Score Breakdown &amp; Rationale
          </p>
          {subScores.map(({ label, value, provenance, weight, explanation }) => (
            <div
              key={label}
              className="space-y-1 p-3 border"
              style={{ backgroundColor: 'var(--color-bg)', borderColor: 'var(--color-border-light)', borderRadius: '6px' }}
            >
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-semibold" style={{ color: 'var(--color-text)' }}>{label}</span>
                  {provenance === 'simulated' ? (
                    <span className="text-[10px] font-medium px-1.5 py-0.2 rounded border bg-amber-50 text-amber-700 border-amber-200">
                      Excluded (Simulated)
                    </span>
                  ) : provenance === 'unavailable' ? (
                    <span className="text-[10px] font-medium px-1.5 py-0.2 rounded border bg-slate-100 text-slate-600 border-slate-200">
                      Unavailable
                    </span>
                  ) : (
                    <span className="text-[10px] font-medium px-1.5 py-0.2 rounded border bg-teal-50 text-teal-700 border-teal-200">
                      Weight: {weight != null ? `${weight}%` : 'Verified'}
                    </span>
                  )}
                </div>
                <span className="font-bold tabular-nums" style={{ color: provenance === 'real' ? 'var(--color-blue)' : '#64748b' }}>
                  {value?.toFixed(1) ?? '—'}
                </span>
              </div>
              <ScoreBar value={value} />
              <p className="text-[11px] pt-1 leading-normal flex items-start gap-1" style={{ color: 'var(--color-text-faint)' }}>
                <Info className="w-3 h-3 shrink-0 mt-0.5" />
                <span>{explanation}</span>
              </p>
            </div>
          ))}
          {backendExplanations.length > 0 && (
            <div className="pt-2 border-t space-y-1" style={{ borderColor: 'var(--color-border-light)' }}>
              <p className="text-[11px] font-semibold uppercase tracking-wide flex items-center gap-1" style={{ color: 'var(--color-text-faint)' }}>
                <HelpCircle className="w-3 h-3" /> Scoring Audit Log
              </p>
              <ul className="list-disc list-inside text-[11px] space-y-0.5 pl-1" style={{ color: 'var(--color-text-faint)' }}>
                {backendExplanations.map((exp, i) => <li key={i}>{exp}</li>)}
              </ul>
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--color-text-faint)' }}>Domain Breakdown</p>
          {['Clinical Evidence', 'Scientific Literature', 'Market Intelligence', 'Patent Landscape'].map((label) => (
            <div key={label} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span style={{ color: 'var(--color-text-faint)' }}>{label}</span>
                <span style={{ color: 'var(--color-border)' }}>—</span>
              </div>
              <ScoreBar value={0} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
