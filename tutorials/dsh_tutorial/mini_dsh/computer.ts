/**
 * Computer Use 教学抽象。
 * mini_dsh 不直接操控真实桌面，只描述动作、审批和审计边界。
 */
export interface ComputerAction {
  type: 'click' | 'type' | 'screenshot' | 'scroll';
  target?: string;
  text?: string;
}

export class ComputerUseService {
  readonly actions: ComputerAction[] = [];

  submit(action: ComputerAction, approved: boolean): ComputerAction[] {
    if (!approved) throw new Error('Computer Use 动作未获审批');
    this.actions.push(action);
    return this.actions;
  }

  describe(): Array<{ action: string; risk: string }> {
    return [
      { action: 'click', risk: '可能触发提交或授权' },
      { action: 'type', risk: '可能输入敏感信息' },
      { action: 'screenshot', risk: '可能捕获隐私内容' },
    ];
  }
}
