import { useState, useRef, useCallback, useEffect } from 'react';
import { streamResearch } from '../services/researchService';

/**
 * useResearch
 * Manages research execution lifecycle: idle -> loading -> success | error,
 * tracking completedEvents monotonically for parallel SSE agents.
 */
export function useResearch() {
  const [status, setStatus]                   = useState('idle');
  const [statusMessage, setStatusMessage]     = useState('');
  const [lastEvent, setLastEvent]             = useState('');
  const [completedEvents, setCompletedEvents] = useState({});
  const [eventMeta, setEventMeta]             = useState({});
  const [data, setData]                       = useState(null);
  const [errorMessage, setErrorMessage]       = useState('');

  const esRef = useRef(null);

  const reset = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
    setStatus('idle');
    setStatusMessage('');
    setLastEvent('');
    setCompletedEvents({});
    setEventMeta({});
    setData(null);
    setErrorMessage('');
  }, []);

  const runResearch = useCallback((moleculeName) => {
    if (!moleculeName?.trim()) return;

    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }

    setStatus('loading');
    setStatusMessage('Initializing parallel research pipeline…');
    setLastEvent('research_started');
    setCompletedEvents({});
    setEventMeta({});
    setData(null);
    setErrorMessage('');

    const es = streamResearch(
      moleculeName.trim(),
      (message, eventName, payload) => {
        setStatusMessage(message);
        if (eventName) {
          setLastEvent(eventName);
          if (eventName.endsWith('_completed')) {
            setCompletedEvents((prev) => (prev[eventName] ? prev : { ...prev, [eventName]: true }));
            if (payload) {
              setEventMeta((prev) => ({ ...prev, [eventName]: payload }));
            }
          }
        }
      },
      (researchContext) => {
        setData(researchContext);
        setStatus('success');
        setLastEvent('research_completed');
        setCompletedEvents((prev) => ({
          ...prev,
          clinical_completed: true,
          literature_completed: true,
          market_completed: true,
          patent_completed: true,
          repurposing_completed: true,
          aggregation_completed: true,
          scoring_completed: true,
        }));
        esRef.current = null;
      },
      (message) => {
        setErrorMessage(message);
        setStatus('error');
        setLastEvent('research_failed');
        esRef.current = null;
      }
    );

    esRef.current = es;
  }, []);

  useEffect(() => {
    return () => {
      if (esRef.current) {
        esRef.current.close();
        esRef.current = null;
      }
    };
  }, []);

  return { status, statusMessage, lastEvent, completedEvents, eventMeta, data, errorMessage, runResearch, reset };
}
