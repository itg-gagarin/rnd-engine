// If a page crashes while drawing, show what went wrong instead of a blank screen (owner, 10 Dec 2026: a finished
// costing opened as an empty page). The message is what to send to whoever maintains the app. Resets on another page.
import { Component, type ReactNode } from 'react';

interface State { error: Error | null; path: string }

export class ErrorBoundary extends Component<{ children: ReactNode; path: string }, State> {
  state: State = { error: null, path: this.props.path };
  static getDerivedStateFromError(error: Error) { return { error }; }
  static getDerivedStateFromProps(props: { path: string }, state: State) {
    return props.path !== state.path ? { error: null, path: props.path } : null;   // moving to another page clears it
  }
  componentDidCatch(error: Error) { console.error('page error', error); }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="m-6 grid max-w-2xl gap-3 rounded-2xl border border-[#ecc4bd] bg-[#fbefec] p-6">
        <div className="text-lg font-bold">This page could not be shown</div>
        <p className="!m-0 text-sm">Something in this page's data was not what the screen expected. The data itself is safe.
          Send a screenshot of this box to the app's maintainer.</p>
        <pre className="!m-0 whitespace-pre-wrap rounded-lg bg-white p-3 font-mono text-xs">{this.state.error.message}{'\n'}{(this.state.error.stack || '').split('\n').slice(1, 4).join('\n')}</pre>
        <div className="flex gap-2">
          <button className="rounded-xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground" onClick={() => this.setState({ error: null })}>Try again</button>
          <a className="rounded-xl border border-border px-4 py-2 text-sm font-medium" href="/">Back to the dashboard</a>
        </div>
      </div>
    );
  }
}
