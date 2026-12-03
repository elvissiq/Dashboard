import { Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { PoLanguageService } from '@po-ui/ng-components';
import { TemaService } from './tema';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet],
  template: '<router-outlet />',
})
export class App {
  constructor() {
    inject(PoLanguageService).setLanguageDefault('pt');
    const tema = inject(TemaService);
    tema.aplicar(tema.atual());
  }
}
