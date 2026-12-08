<script setup lang="ts">
import { ref, watchEffect } from 'vue';
import {
  Delete02Icon,
  Logout01Icon,
  MoreHorizontalIcon,
  Moon02Icon,
  Settings01Icon,
  Sun03Icon,
} from '@hugeicons/core-free-icons';
import { HugeiconsIcon } from '@hugeicons/vue';
import { Avatar, AvatarFallback } from '@/shared/ui/primitives/avatar';
import { Button } from '@/shared/ui/primitives/button';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/shared/ui/primitives/dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/shared/ui/primitives/dropdown-menu';
import { Input } from '@/shared/ui/primitives/input';
import { Label } from '@/shared/ui/primitives/label';
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '@/shared/ui/primitives/sheet';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/ui/primitives/tabs';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/shared/ui/primitives/tooltip';

const params = new URLSearchParams(window.location.search);
const dark = ref(params.get('theme') === 'dark');
const variants = ['default', 'outline', 'secondary', 'ghost', 'destructive', 'link'] as const;

watchEffect(() => document.documentElement.classList.toggle('dark', dark.value));
</script>

<template>
  <TooltipProvider>
    <main class="bg-background text-foreground min-h-screen p-8 font-sans text-sm">
      <div class="mx-auto flex max-w-3xl flex-col gap-8">
        <header class="flex items-center justify-between">
          <h1 class="text-base font-semibold">UI primitives</h1>
          <Button variant="outline" size="sm" @click="dark = !dark">
            <HugeiconsIcon :icon="dark ? Sun03Icon : Moon02Icon" data-icon="inline-start" />
            {{ dark ? 'Light mode' : 'Dark mode' }}
          </Button>
        </header>

        <section class="flex flex-col gap-3" aria-labelledby="buttons-heading">
          <h2 id="buttons-heading" class="text-muted-foreground text-xs font-medium">Button</h2>
          <div class="flex flex-wrap items-center gap-2">
            <Button v-for="variant in variants" :key="variant" :variant="variant">
              {{ variant[0]?.toUpperCase() + variant.slice(1) }}
            </Button>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <Button size="xs">Extra small</Button>
            <Button size="sm">Small</Button>
            <Button>Default</Button>
            <Button size="lg">Large</Button>
            <Button variant="destructive">
              <HugeiconsIcon :icon="Delete02Icon" data-icon="inline-start" />
              Delete
            </Button>
            <Button disabled>Disabled</Button>
          </div>
        </section>

        <section class="flex flex-col gap-3" aria-labelledby="fields-heading">
          <h2 id="fields-heading" class="text-muted-foreground text-xs font-medium">
            Label and input
          </h2>
          <div class="grid max-w-sm gap-2">
            <Label for="preview-email">Email</Label>
            <Input id="preview-email" type="email" placeholder="name@example.com" />
          </div>
          <div class="grid max-w-sm gap-2">
            <Label for="preview-invalid">Business name</Label>
            <Input id="preview-invalid" aria-invalid="true" default-value="Acme" />
          </div>
        </section>

        <section class="flex flex-col gap-3" aria-labelledby="tabs-heading">
          <h2 id="tabs-heading" class="text-muted-foreground text-xs font-medium">Tabs</h2>
          <Tabs default-value="account">
            <TabsList>
              <TabsTrigger value="account">Account</TabsTrigger>
              <TabsTrigger value="security">Security</TabsTrigger>
              <TabsTrigger value="admin" disabled>Admin</TabsTrigger>
            </TabsList>
            <TabsContent value="account">Account settings.</TabsContent>
            <TabsContent value="security">Security settings.</TabsContent>
          </Tabs>
          <Tabs default-value="matches">
            <TabsList variant="line">
              <TabsTrigger value="matches">Matches</TabsTrigger>
              <TabsTrigger value="prospects">Prospects</TabsTrigger>
            </TabsList>
          </Tabs>
        </section>

        <section class="flex flex-col gap-3" aria-labelledby="overlays-heading">
          <h2 id="overlays-heading" class="text-muted-foreground text-xs font-medium">
            Avatar, menu, tooltip, dialog and sheet
          </h2>
          <div class="flex flex-wrap items-center gap-3">
            <Avatar><AvatarFallback>AB</AvatarFallback></Avatar>
            <Avatar size="sm"><AvatarFallback>AB</AvatarFallback></Avatar>

            <DropdownMenu>
              <DropdownMenuTrigger as-child>
                <Button variant="outline" size="icon" aria-label="More actions">
                  <HugeiconsIcon :icon="MoreHorizontalIcon" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start" class="w-56">
                <DropdownMenuLabel>ada@example.test</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem>
                  <HugeiconsIcon :icon="Settings01Icon" />
                  Settings
                </DropdownMenuItem>
                <DropdownMenuItem variant="destructive">
                  <HugeiconsIcon :icon="Logout01Icon" />
                  Sign out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>

            <Tooltip>
              <TooltipTrigger as-child>
                <Button variant="ghost" size="icon" aria-label="Settings">
                  <HugeiconsIcon :icon="Settings01Icon" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>Settings</TooltipContent>
            </Tooltip>

            <Dialog>
              <DialogTrigger as-child>
                <Button variant="outline">Open dialog</Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Edit business card</DialogTitle>
                  <DialogDescription>Shown at the top of your profile.</DialogDescription>
                </DialogHeader>
                <div class="grid gap-2">
                  <Label for="preview-name">Name</Label>
                  <Input id="preview-name" default-value="Ada Browser" />
                </div>
                <DialogFooter>
                  <DialogClose as-child>
                    <Button variant="outline">Cancel</Button>
                  </DialogClose>
                  <Button>Save</Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>

            <Sheet>
              <SheetTrigger as-child>
                <Button variant="outline">Open sheet</Button>
              </SheetTrigger>
              <SheetContent>
                <SheetHeader>
                  <SheetTitle>Match detail</SheetTitle>
                  <SheetDescription>Why this company matches your ideal clients.</SheetDescription>
                </SheetHeader>
              </SheetContent>
            </Sheet>
          </div>
        </section>
      </div>
    </main>
  </TooltipProvider>
</template>
