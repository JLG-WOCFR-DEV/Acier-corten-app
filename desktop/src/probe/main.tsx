import { StrictMode, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Loader2Icon } from 'lucide-react';
import { ThemeProvider, useTheme } from '@/components/theme-provider';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet';
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { PROBE_THEME_STORAGE_KEY, motifPreviewStaysOpen, targetInsideDialog } from '@/shellContract';
import { THICKNESS_UNIT, readThicknessMm, thicknessError, thicknessFieldValue } from './thicknessField';
import './shadcn.css';

function ProbeBoard() {
  const { theme, setTheme } = useTheme();
  const [commands, setCommands] = useState(0);
  const [rejected, setRejected] = useState(0);
  const [menuCommands, setMenuCommands] = useState(0);
  const [family, setFamily] = useState('vegetal');
  const [familyChanges, setFamilyChanges] = useState(0);
  const [thickness, setThickness] = useState<number | null>(3);
  const [previewOpen, setPreviewOpen] = useState(false);
  const previewReturn = useRef<HTMLElement | null>(null);
  const previewTitle = useRef<HTMLHeadingElement>(null);
  const error = thicknessError(thickness);
  const reading = error
    ? 'Épaisseur retenue : aucune'
    : `Épaisseur retenue : ${new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 6 }).format(thickness ?? 0)} ${THICKNESS_UNIT}`;

  useEffect(() => {
    if (!previewOpen) return;
    previewTitle.current?.focus({ preventScroll: true });
    function onKey(event: KeyboardEvent) {
      if (
        motifPreviewStaysOpen(event.key, event.altKey, event.ctrlKey, event.metaKey, targetInsideDialog(event.target))
      )
        return;
      event.preventDefault();
      event.stopPropagation();
      setPreviewOpen(false);
      previewReturn.current?.focus();
    }
    window.addEventListener('keydown', onKey, true);
    return () => window.removeEventListener('keydown', onKey, true);
  }, [previewOpen]);

  return (
    <main className="mx-auto grid max-w-3xl gap-6 p-6" data-probe="f03" data-theme-preference={theme}>
      <header className="grid gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-lg font-medium">Sonde des composants</h1>
          <Badge>Sonde locale</Badge>
        </div>
        <p>Page locale. Aucun calcul n’est lancé.</p>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Thème de la sonde">
          <Button type="button" onClick={() => setTheme('light')}>
            Clair
          </Button>
          <Button type="button" onClick={() => setTheme('dark')}>
            Sombre
          </Button>
          <Button type="button" onClick={() => setTheme('system')}>
            Système
          </Button>
        </div>
      </header>

      <section className="grid gap-3" aria-label="Actions">
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" id="command" onClick={() => setCommands((count) => count + 1)}>
            Lancer la commande
          </Button>
          <Button type="button" id="disabled-action" disabled onClick={() => setRejected((count) => count + 1)}>
            Action indisponible
          </Button>
          <Button
            type="button"
            id="loading-action"
            disabled
            aria-busy="true"
            onClick={() => setRejected((count) => count + 1)}
          >
            <Loader2Icon aria-hidden="true" />
            Calcul en cours
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button type="button" id="open-menu" />}>Actions</DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onClick={() => setMenuCommands((count) => count + 1)}>
                Noter une action
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <Tooltip>
            <TooltipTrigger render={<Button type="button" id="unit-tip" aria-describedby="unit-tooltip" />}>
              Unité
            </TooltipTrigger>
            <TooltipContent id="unit-tooltip" role="tooltip">
              L’épaisseur reste en millimètres.
            </TooltipContent>
          </Tooltip>
        </div>
        <p
          aria-live="polite"
          data-command-count={commands}
          data-rejected-count={rejected}
          data-menu-count={menuCommands}
        >
          {commands} commande, {menuCommands} action de menu, {rejected} refus
        </p>
      </section>

      <section className="grid gap-3" aria-label="Épaisseur">
        <Field data-invalid={error ? true : undefined}>
          <FieldLabel htmlFor="thickness">Épaisseur ({THICKNESS_UNIT})</FieldLabel>
          <Input
            id="thickness"
            type="number"
            inputMode="decimal"
            min="0.000001"
            step="any"
            value={thicknessFieldValue(thickness)}
            aria-invalid={error ? true : undefined}
            aria-describedby="thickness-unit"
            onChange={(event) => setThickness(readThicknessMm(event.target.valueAsNumber))}
          />
          <FieldDescription id="thickness-unit">
            Unité : {THICKNESS_UNIT}. Une valeur vide n’est pas une épaisseur.
          </FieldDescription>
          <FieldError errors={error ? [{ message: error }] : []} />
        </Field>
        <p id="thickness-reading">{reading}</p>
        {error ? (
          <Alert variant="destructive">
            <AlertTitle>Épaisseur refusée</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : (
          <Alert>
            <AlertTitle>Épaisseur acceptée</AlertTitle>
            <AlertDescription>La valeur reste en {THICKNESS_UNIT}.</AlertDescription>
          </Alert>
        )}
        <Select
          value={family}
          onValueChange={(value, details) => {
            if (value == null) return;
            setFamily(String(value));
            if (details.reason === 'item-press') setFamilyChanges((count) => count + 1);
          }}
        >
          <SelectTrigger id="family" aria-label="Famille affichée">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="vegetal">Végétal</SelectItem>
            <SelectItem value="geometrique">Géométrique</SelectItem>
          </SelectContent>
        </Select>
        <p data-family={family} data-family-changes={familyChanges}>
          Famille affichée : {family === 'vegetal' ? 'Végétal' : 'Géométrique'}. L’unité de l’épaisseur reste le{' '}
          {THICKNESS_UNIT}.
        </p>
      </section>

      <section className="flex flex-wrap gap-2" aria-label="Fenêtres">
        <Dialog>
          <DialogTrigger render={<Button type="button" id="open-probe" />}>Ouvrir le dialogue</DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Dialogue de sonde</DialogTitle>
              <DialogDescription>
                Composant officiel, hors de l’atelier. Le portail suit le thème de la page.
              </DialogDescription>
            </DialogHeader>
          </DialogContent>
        </Dialog>
        <Sheet>
          <SheetTrigger render={<Button type="button" id="open-sheet" />}>Ouvrir le volet</SheetTrigger>
          <SheetContent>
            <SheetHeader>
              <SheetTitle>Volet de sonde</SheetTitle>
              <SheetDescription>Même thème que la page, depuis documentElement.</SheetDescription>
            </SheetHeader>
          </SheetContent>
        </Sheet>
        <Button
          type="button"
          id="open-preview"
          onClick={(event) => {
            previewReturn.current = event.currentTarget;
            setPreviewOpen(true);
          }}
        >
          Voir le motif
        </Button>
      </section>
      {previewOpen && (
        <aside className="grid gap-2 rounded-lg border p-4" aria-label="Aperçu de Ramures" data-preview="open">
          <div className="flex items-start justify-between gap-2">
            <h2 ref={previewTitle} tabIndex={-1} className="text-base font-medium">
              Ramures
            </h2>
            <Button
              type="button"
              onClick={() => {
                setPreviewOpen(false);
                previewReturn.current?.focus();
              }}
              aria-label="Fermer l’aperçu"
            >
              Fermer
            </Button>
          </div>
          <p>Aperçu local. Échap le ferme, sauf si un dialogue a le focus.</p>
        </aside>
      )}

      <Tabs defaultValue="etats">
        <TabsList aria-label="Sections de la sonde">
          <TabsTrigger value="etats">États</TabsTrigger>
          <TabsTrigger value="tableau">Tableau</TabsTrigger>
        </TabsList>
        <TabsContent value="etats">Les commandes, le champ et les fenêtres restent au-dessus.</TabsContent>
        <TabsContent value="tableau">
          <Table>
            <TableCaption>États montrés sur cette page</TableCaption>
            <TableHeader>
              <TableRow>
                <TableHead>Composant</TableHead>
                <TableHead>État</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell>Épaisseur</TableCell>
                <TableCell>{thickness === null ? 'vide' : `${thickness} ${THICKNESS_UNIT}`}</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Commande</TableCell>
                <TableCell>{commands} envoi</TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </TabsContent>
      </Tabs>
    </main>
  );
}

function Probe() {
  return (
    <ThemeProvider defaultTheme="system" storageKey={PROBE_THEME_STORAGE_KEY}>
      <TooltipProvider>
        <ProbeBoard />
      </TooltipProvider>
    </ThemeProvider>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Probe />
  </StrictMode>,
);
