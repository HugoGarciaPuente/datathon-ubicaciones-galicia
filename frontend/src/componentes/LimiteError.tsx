import { Component, type ReactNode } from "react";
import { textos } from "../i18n/estado";

interface Props {
  children: ReactNode;
  reiniciarCon?: string;
}

interface Estado {
  error: boolean;
}

/** Evita pantallas en blanco si falla la carga diferida de un fragmento o un error inesperado de renderizado. */
export class LimiteError extends Component<Props, Estado> {
  state: Estado = { error: false };

  static getDerivedStateFromError(): Estado {
    return { error: true };
  }

  componentDidUpdate(prev: Props) {
    if (this.state.error && prev.reiniciarCon !== this.props.reiniciarCon) {
      this.setState({ error: false });
    }
  }

  render() {
    if (!this.state.error) return this.props.children;
    const t = textos();
    return (
      <div className="pagina">
        <p className="aviso error" role="alert">{t.comun.errorApi(500)}</p>
        <div className="acciones">
          <button type="button" className="boton" onClick={() => window.location.reload()}>
            {t.app.inicio}
          </button>
        </div>
      </div>
    );
  }
}
