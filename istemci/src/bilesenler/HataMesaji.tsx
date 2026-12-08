export function HataMesaji({ mesaj }: { mesaj: string | null }) {
  if (!mesaj) return null;
  return (
    <p className="hata-kutusu" role="alert">
      {mesaj}
    </p>
  );
}
