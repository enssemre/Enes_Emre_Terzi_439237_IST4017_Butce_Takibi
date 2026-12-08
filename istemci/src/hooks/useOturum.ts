import { useContext } from 'react';
import { OturumContext, type OturumBaglami } from '../context/OturumContext.tsx';

export function useOturum(): OturumBaglami {
  const baglam = useContext(OturumContext);
  if (baglam === null) {
    throw new Error('useOturum yalnızca OturumProvider içinde kullanılabilir');
  }
  return baglam;
}
