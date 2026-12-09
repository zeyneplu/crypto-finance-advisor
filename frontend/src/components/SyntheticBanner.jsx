export default function SyntheticBanner() {
  return (
    <div className="banner" role="alert" aria-label="Synthetic data warning">
      <strong>Synthetic data.</strong> The backend is in fixtures mode: these are made-up prices
      (a random walk), not real market history. Every number on this page, including the
      signal and the model score, describes invented data.
    </div>
  )
}
