import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Api } from '../api';

const ERROS: Record<string, string> = {
  nao_autorizado: 'Esta conta Google não tem acesso ao Dashboard.',
  access_denied: 'O login foi cancelado.',
};

@Component({
  selector: 'app-login',
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class Login implements OnInit {
  private api = inject(Api);
  private router = inject(Router);
  private rota = inject(ActivatedRoute);
  readonly erro = signal('');
  readonly carregando = signal(false);

  ngOnInit() {
    const e = this.rota.snapshot.queryParamMap.get('erro');
    if (e) this.erro.set(ERROS[e] ?? 'Não foi possível entrar. Tente de novo.');
    // Já logado? Vai direto para os clientes.
    this.api.me().subscribe({ next: () => this.router.navigateByUrl('/clientes'), error: () => {} });
  }

  entrar() {
    this.carregando.set(true);
    window.location.href = '/api/auth/login';
  }
}
