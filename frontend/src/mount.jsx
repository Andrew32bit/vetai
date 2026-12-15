import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";

export function mount(root) {
  ReactDOM.createRoot(root).render(<App />);
}
