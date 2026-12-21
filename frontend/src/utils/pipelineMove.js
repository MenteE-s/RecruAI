/**
 * Pure stage-move for the hiring pipeline board.
 *
 * The card is moved between stage lists in one immutable update so the
 * optimistic UI and the rollback (restore the previous object) cannot half
 * apply. Returns the same object when the card is not in the source stage,
 * which lets the caller skip a pointless request.
 */

export function moveBetweenStages(stages, applicationId, fromStage, toStage) {
  if (!stages || fromStage === toStage) return stages;
  const from = stages[fromStage] || [];
  const candidate = from.find((c) => c?.application?.id === applicationId);
  if (!candidate) return stages;
  return {
    ...stages,
    [fromStage]: from.filter((c) => c?.application?.id !== applicationId),
    [toStage]: [...(stages[toStage] || []), candidate],
  };
}
