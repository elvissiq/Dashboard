import { Routes } from '@angular/router';
import { Login } from './login/login';
import { Shell } from './shell/shell';
import { Clientes } from './clientes/clientes';
import { ClienteDetalhe } from './cliente/cliente';

export const routes: Routes = [
  { path: 'login', component: Login, title: 'Entrar · Controle de Uso' },
  {
    path: '',
    component: Shell,
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'clientes' },
      { path: 'clientes', component: Clientes, title: 'Clientes · Controle de Uso' },
      { path: 'clientes/:id', component: ClienteDetalhe, title: 'Cliente · Controle de Uso' },
    ],
  },
  { path: '**', redirectTo: 'clientes' },
];
