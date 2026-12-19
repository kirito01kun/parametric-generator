import { Component, type ReactNode } from "react";

type Props = { children: ReactNode };
type State = { failed: boolean };

/** Catches a failure in the 3D view (for example a browser without WebGL) so the rest of the app keeps working. */
export default class ViewportBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="viewport__empty" role="alert">
        <p className="empty__lead">The 3D view can't start</p>
        <p className="empty__body">This browser may not support WebGL. The settings and the checks still work.</p>
      </div>
    );
  }
}
