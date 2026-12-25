export interface Job {
  id: string;
  task: string;
  schedule: string;
  status: 'queued' | 'running' | 'done' | 'cancelled';
  result?: string;
}

/**
 * 最小任务调度服务。
 * 真实 DSH 的 schedule/jobs 可持久化并触发会话；教学版用内存队列表达任务生命周期。
 */
export class JobService {
  private jobs = new Map<string, Job>();

  create(id: string, task: string, schedule = 'manual'): Job {
    const job: Job = { id, task, schedule, status: 'queued' };
    this.jobs.set(id, job);
    return job;
  }

  async run(id: string): Promise<Job> {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`任务不存在：${id}`);
    job.status = 'running';
    job.result = `已执行：${job.task}`;
    job.status = 'done';
    return job;
  }

  cancel(id: string): Job {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`任务不存在：${id}`);
    job.status = 'cancelled';
    return job;
  }

  list(): Job[] {
    return [...this.jobs.values()];
  }
}
