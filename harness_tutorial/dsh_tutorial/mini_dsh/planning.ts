export interface TodoItem {
  id: string;
  title: string;
  status: 'pending' | 'in_progress' | 'completed';
}

export interface Plan {
  id: string;
  markdown: string;
  approved: boolean;
}

/** 任务规划三件套：Goal 给方向，Plan 给方案，Todo 管执行。 */
export class PlanningService {
  goal?: string;
  private plans: Plan[] = [];
  private todos: TodoItem[] = [];

  setGoal(goal: string): void {
    this.goal = goal;
  }

  addPlan(id: string, markdown: string): Plan {
    const plan: Plan = { id, markdown, approved: false };
    this.plans.push(plan);
    return plan;
  }

  approvePlan(id: string): void {
    const plan = this.plans.find((item) => item.id === id);
    if (!plan) throw new Error(`计划不存在：${id}`);
    plan.approved = true;
  }

  listPlans(): Plan[] {
    return this.plans;
  }

  addTodo(id: string, title: string): TodoItem {
    const item: TodoItem = { id, title, status: 'pending' };
    this.todos.push(item);
    return item;
  }

  updateTodo(id: string, status: TodoItem['status']): void {
    const item = this.todos.find((todo) => todo.id === id);
    if (!item) throw new Error(`待办不存在：${id}`);
    item.status = status;
  }

  listTodos(): TodoItem[] {
    return this.todos;
  }
}
