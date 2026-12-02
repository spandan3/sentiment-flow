import { formatSentiment, formatTime, relativeDate, scoreTone, sentimentTone, momentLabel } from './format'

describe('format helpers', () => {
  it('formats durations', () => {
    expect(formatTime(0)).toBe('0:00')
    expect(formatTime(65.4)).toBe('1:05')
    expect(formatTime(3725)).toBe('1:02:05')
    expect(formatTime(null)).toBe('–')
  })

  it('formats sentiment with a sign', () => {
    expect(formatSentiment(0.4321)).toBe('+0.43')
    expect(formatSentiment(-0.5)).toBe('-0.50')
    expect(formatSentiment(-0.001)).toBe('0.00')
    expect(formatSentiment(undefined)).toBe('–')
  })

  it('maps sentiment and scores to tones using the backend thresholds', () => {
    expect(sentimentTone(0.05)).toBe('pos')
    expect(sentimentTone(0.04)).toBe('neu')
    expect(sentimentTone(-0.05)).toBe('neg')
    expect(scoreTone(85)).toBe('good')
    expect(scoreTone(55)).toBe('ok')
    expect(scoreTone(12)).toBe('bad')
    expect(scoreTone(null)).toBe('none')
  })

  it('describes dates relative to now', () => {
    const now = new Date('2026-06-01T12:00:00Z')
    expect(relativeDate('2026-06-01T11:59:30Z', now)).toBe('just now')
    expect(relativeDate('2026-06-01T11:15:00Z', now)).toBe('45 min ago')
    expect(relativeDate('2026-06-01T02:00:00Z', now)).toBe('10 h ago')
    expect(relativeDate('2026-05-29T12:00:00Z', now)).toBe('3 d ago')
  })

  it('labels moment types', () => {
    expect(momentLabel('churn_risk')).toBe('Churn risk')
    expect(momentLabel('something_new')).toBe('something new')
  })
})
