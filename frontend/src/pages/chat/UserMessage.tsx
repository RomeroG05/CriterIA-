import { memo } from "react";
import type { UserItem } from "../../state/chat";
import { ReactButton, Reactions } from "./Reactions";

export const UserMessage = memo(function UserMessage({ item, reactKey }: { item: UserItem; reactKey?: string }) {
  return (
    <article className="msg user" data-fresh={item.fresh || undefined}>
      <div className="bubble-wrap">
        {reactKey ? <ReactButton target={reactKey} className="bubble-react" /> : null}
        <div className="bubble">{item.content}</div>
        {reactKey ? <Reactions target={reactKey} side="start" /> : null}
      </div>
    </article>
  );
});
