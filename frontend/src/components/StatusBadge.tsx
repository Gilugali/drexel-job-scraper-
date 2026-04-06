import type { Job } from '../types'

interface Props {
  job: Job
}

export function StatusBadge({ job }: Props) {
  if (job.applied) {
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-green-100 text-green-700">
        Applied
      </span>
    )
  }
  if (job.emailed) {
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-700">
        Notified
      </span>
    )
  }
  return (
    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-blue-700">
      New
    </span>
  )
}
