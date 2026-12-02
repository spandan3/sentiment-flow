import { fireEvent, render, screen } from '@testing-library/react'
import QAScorecard from './QAScorecard'
import MomentList from './MomentList'
import Transcript from './Transcript'
import type { Moment, QACriterion, Segment } from '../lib/api'

const criteria: QACriterion[] = [
  { key: 'greeting', label: 'Professional greeting', max_points: 10, points: 10, applicable: true, evidence: 'Agent said hi' },
  { key: 'trajectory', label: 'Customer sentiment trajectory', max_points: 25, points: 12.5, applicable: true, evidence: 'from -0.2 to +0.1' },
  { key: 'closing', label: 'Courteous close', max_points: 5, points: null, applicable: false, evidence: 'Needs speaker labels' },
]

const segments: Segment[] = [
  { idx: 0, speaker: 'agent', start: 0, end: 3, text: 'Hello there', sentiment: 0.4, label: 'positive', trend: 0 },
  { idx: 1, speaker: 'customer', start: 4, end: 8, text: 'I want a supervisor', sentiment: -0.6, label: 'negative', trend: -0.6 },
]

const moments: Moment[] = [
  { type: 'escalation_request', severity: 'critical', segment: 1, time: 4, speaker: 'customer', text: 'I want a supervisor', detail: 'Asked for a supervisor' },
]

describe('QAScorecard', () => {
  it('shows points, n/a criteria and evidence', () => {
    render(<QAScorecard criteria={criteria} />)
    expect(screen.getByText('10 / 10')).toBeInTheDocument()
    expect(screen.getByText('12.5 / 25')).toBeInTheDocument()
    expect(screen.getByText('n/a')).toBeInTheDocument()
    expect(screen.getByText('Needs speaker labels')).toBeInTheDocument()
  })
})

describe('MomentList', () => {
  it('jumps to the moment segment on click', () => {
    const onSelect = vi.fn()
    render(<MomentList moments={moments} onSelect={onSelect} />)
    fireEvent.click(screen.getByRole('button', { name: /escalation request/i }))
    expect(onSelect).toHaveBeenCalledWith(1)
  })

  it('has an empty state', () => {
    render(<MomentList moments={[]} onSelect={() => {}} />)
    expect(screen.getByText(/nothing flagged/i)).toBeInTheDocument()
  })
})

describe('Transcript', () => {
  it('renders turns with sentiment and moment tags', () => {
    const onSelect = vi.fn()
    render(<Transcript segments={segments} moments={moments} activeIdx={1} onSelect={onSelect} scrollToActive={false} />)
    expect(screen.getByText('-0.60')).toBeInTheDocument()
    expect(screen.getByText('Escalation request')).toBeInTheDocument()
    expect(screen.getByText('I want a supervisor').closest('li')).toHaveClass('active')
    fireEvent.click(screen.getByText('Hello there'))
    expect(onSelect).toHaveBeenCalledWith(0)
  })
})
