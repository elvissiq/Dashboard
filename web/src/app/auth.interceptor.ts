import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

/** Sessão expirada ou sem login: volta para a tela de entrada. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);
  return next(req).pipe(
    catchError((e) => {
      if (e.status === 401 && !router.url.startsWith('/login')) router.navigateByUrl('/login');
      return throwError(() => e);
    }),
  );
};
