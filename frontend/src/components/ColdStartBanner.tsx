export function ColdStartBanner({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <div className="banner banner-warn" role="status">
      Waking up the campus server… this can take up to a minute on free hosting.
    </div>
  );
}
