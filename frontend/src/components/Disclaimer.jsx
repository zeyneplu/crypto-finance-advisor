// Always rendered, whatever the loading or error state.
export default function Disclaimer() {
  return (
    <aside className="disclaimer" role="note" aria-label="Disclaimer">
      <strong>Educational project, not financial advice.</strong> The signals below come from
      simple textbook rules and a small model. They have not been backtested on real markets.
      Do not make investment decisions based on them.
    </aside>
  )
}
