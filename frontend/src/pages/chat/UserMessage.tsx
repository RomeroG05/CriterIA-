import { memo } from "react";
import type { UserItem } from "../../state/chat";

export const UserMessage = memo(function UserMessage({ item }: { item: UserItem }) {
  return (
    <article className="msg user" data-fresh={item.fresh || undefined}>
      <div className="bubble">{item.content}</div>
    </article>
  );
});
