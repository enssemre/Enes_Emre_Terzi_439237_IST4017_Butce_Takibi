export function Yukleniyor({ mesaj = 'Yükleniyor…' }: { mesaj?: string }) {
  return (
    <p className="bilgi" role="status" aria-live="polite">
      {mesaj}
    </p>
  );
}
