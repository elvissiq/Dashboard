import { Injectable, inject, signal } from '@angular/core';
import { PoThemeService, PoThemeTypeEnum, poThemeDefault } from '@po-ui/ng-components';
import { Tema } from './api';

const CHAVE = 'dashboard.tema';

/** Aplica o tema (Sistema, Claro ou Escuro) com o PoThemeService e acompanha o tema do sistema. */
@Injectable({ providedIn: 'root' })
export class TemaService {
  private po = inject(PoThemeService);
  private midia = window.matchMedia('(prefers-color-scheme: dark)');
  readonly atual = signal<Tema>(this.lerLocal());

  constructor() {
    this.midia.addEventListener('change', () => this.atual() === 'Sistema' && this.aplicar('Sistema'));
  }

  aplicar(tema: Tema) {
    this.atual.set(tema);
    try {
      localStorage.setItem(CHAVE, tema);
    } catch {}
    const escuro = tema === 'Escuro' || (tema === 'Sistema' && this.midia.matches);
    this.po.setTheme(poThemeDefault, escuro ? PoThemeTypeEnum.dark : PoThemeTypeEnum.light, undefined, false);
    document.documentElement.classList.toggle('tema-escuro', escuro);
  }

  private lerLocal(): Tema {
    try {
      const t = localStorage.getItem(CHAVE);
      if (t === 'Claro' || t === 'Escuro' || t === 'Sistema') return t;
    } catch {}
    return 'Sistema';
  }
}
