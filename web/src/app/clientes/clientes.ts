import { DatePipe } from '@angular/common';
import { Component, OnInit, ViewChild, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import {
  PoModalAction,
  PoModalComponent,
  PoModule,
  PoNotificationService,
  PoPageAction,
} from '@po-ui/ng-components';
import { Subject, debounceTime } from 'rxjs';
import { Api, Cliente, DadosCnpj, mensagemErro } from '../api';

@Component({
  selector: 'app-clientes',
  imports: [PoModule, FormsModule, DatePipe],
  templateUrl: './clientes.html',
  styleUrl: './clientes.css',
})
export class Clientes implements OnInit {
  private api = inject(Api);
  private router = inject(Router);
  private aviso = inject(PoNotificationService);
  @ViewChild('modalNovo', { static: true }) modalNovo!: PoModalComponent;

  readonly clientes = signal<Cliente[]>([]);
  readonly carregando = signal(true);
  readonly bemVindo = signal(false);
  busca = '';
  private busca$ = new Subject<string>();

  // cadastro
  cnpj = '';
  readonly consultando = signal(false);
  readonly dados = signal<DadosCnpj | null>(null);
  readonly avisoCnpj = signal('');
  nomeFantasia = '';

  readonly acoes: PoPageAction[] = [{ label: 'Novo cliente', icon: 'an an-plus', action: () => this.abrirNovo() }];

  readonly cadastrar: PoModalAction = {
    label: 'Cadastrar cliente',
    action: () => this.salvar(),
    disabled: true,
  };
  readonly cancelar: PoModalAction = { label: 'Cancelar', action: () => this.modalNovo.close() };

  constructor() {
    this.bemVindo.set(inject(ActivatedRoute).snapshot.queryParamMap.has('bemvindo'));
    this.busca$.pipe(debounceTime(300)).subscribe(() => this.carregar());
  }

  ngOnInit() {
    this.carregar();
  }

  carregar() {
    this.carregando.set(true);
    this.api.clientes(this.busca.trim()).subscribe({
      next: (l) => {
        this.clientes.set(l);
        this.carregando.set(false);
      },
      error: () => this.carregando.set(false),
    });
  }

  buscar(texto: string) {
    this.busca = texto ?? '';
    this.busca$.next(this.busca);
  }

  abrir(c: Cliente) {
    this.router.navigate(['/clientes', c.id]);
  }

  abrirNovo() {
    this.cnpj = '';
    this.nomeFantasia = '';
    this.dados.set(null);
    this.avisoCnpj.set('');
    this.cadastrar.disabled = true;
    this.modalNovo.open();
  }

  consultar() {
    const cnpj = (this.cnpj || '').trim();
    if (!cnpj) return;
    this.consultando.set(true);
    this.dados.set(null);
    this.avisoCnpj.set('');
    this.cadastrar.disabled = true;
    this.api.consultarCnpj(cnpj).subscribe({
      next: (r) => {
        this.consultando.set(false);
        if (r.existente) {
          this.aviso.information(`Este CNPJ já está cadastrado como ${r.existente.nome_fantasia}.`);
          this.modalNovo.close();
          this.abrir(r.existente);
          return;
        }
        const d = r.dados!;
        this.dados.set(d);
        this.avisoCnpj.set(r.aviso ?? '');
        this.nomeFantasia = d.nome_fantasia || d.razao_social || '';
        this.cadastrar.disabled = false;
      },
      error: (e) => {
        this.consultando.set(false);
        this.aviso.error(mensagemErro(e));
      },
    });
  }

  salvar() {
    const d = this.dados();
    if (!d) return;
    if (!this.nomeFantasia.trim()) {
      this.aviso.warning('Informe o nome fantasia.');
      return;
    }
    this.cadastrar.loading = true;
    this.api.criarCliente({ ...d, nome_fantasia: this.nomeFantasia.trim() }).subscribe({
      next: (c) => {
        this.cadastrar.loading = false;
        this.modalNovo.close();
        this.aviso.success(`${c.nome_fantasia} cadastrado.`);
        this.abrir(c);
      },
      error: (e) => {
        this.cadastrar.loading = false;
        this.aviso.error(mensagemErro(e));
      },
    });
  }

  iniciais(nome: string) {
    return nome
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0].toUpperCase())
      .join('');
  }
}
