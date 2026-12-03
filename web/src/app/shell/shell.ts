import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { Router, RouterOutlet } from '@angular/router';
import { PoMenuItem, PoModule, PoToolbarAction, PoToolbarProfile } from '@po-ui/ng-components';
import { Api, Tema, Usuario } from '../api';
import { TemaService } from '../tema';

@Component({
  selector: 'app-shell',
  imports: [PoModule, RouterOutlet],
  templateUrl: './shell.html',
})
export class Shell implements OnInit {
  private api = inject(Api);
  private router = inject(Router);
  readonly tema = inject(TemaService);
  readonly usuario = signal<Usuario | null>(null);

  readonly menus: PoMenuItem[] = [
    { label: 'Clientes', icon: 'an an-buildings', shortLabel: 'Clientes', link: '/clientes' },
  ];

  readonly perfil = computed<PoToolbarProfile | undefined>(() => {
    const u = this.usuario();
    return u ? { title: u.nome, subtitle: u.email, avatar: u.foto ?? undefined } : undefined;
  });

  readonly acoesPerfil = computed<PoToolbarAction[]>(() => {
    const atual = this.tema.atual();
    const item = (t: Tema, icon: string): PoToolbarAction => ({
      label: `Tema ${t.toLowerCase()}${t === atual ? ' ✓' : ''}`,
      icon,
      action: () => this.mudarTema(t),
    });
    return [
      item('Sistema', 'an an-desktop'),
      item('Claro', 'an an-sun'),
      item('Escuro', 'an an-moon'),
      { label: 'Sair', icon: 'an an-sign-out', separator: true, type: 'danger', action: () => this.sair() },
    ];
  });

  ngOnInit() {
    this.api.me().subscribe((u) => {
      this.usuario.set(u);
      if (u.tema !== this.tema.atual()) this.tema.aplicar(u.tema);
    });
  }

  mudarTema(t: Tema) {
    this.tema.aplicar(t);
    this.api.salvarTema(t).subscribe();
  }

  sair() {
    this.api.logout().subscribe(() => this.router.navigateByUrl('/login'));
  }
}
