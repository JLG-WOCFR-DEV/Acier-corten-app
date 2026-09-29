import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';
import {ThemeProvider} from '@/components/theme-provider';
import {Button} from '@/components/ui/button';
import {Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger} from '@/components/ui/dialog';
import {PROBE_THEME_STORAGE_KEY} from '@/shellContract';
import './shadcn.css';

function Probe() {
  return (
    <ThemeProvider defaultTheme="system" storageKey={PROBE_THEME_STORAGE_KEY}>
      <main className="grid min-h-screen place-items-center gap-4 p-6" data-probe="f01">
        <h1 className="text-lg font-medium">Sonde shadcn</h1>
        <Dialog>
          <DialogTrigger render={<Button id="open-probe" />}>Ouvrir le dialogue</DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Dialogue de sonde</DialogTitle>
              <DialogDescription>Composant officiel, hors de l’atelier.</DialogDescription>
            </DialogHeader>
          </DialogContent>
        </Dialog>
      </main>
    </ThemeProvider>
  );
}

createRoot(document.getElementById('root')!).render(<StrictMode><Probe /></StrictMode>);
