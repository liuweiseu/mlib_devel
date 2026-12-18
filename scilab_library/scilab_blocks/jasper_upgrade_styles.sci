/*
jasper_upgrade_styles gives the casper blocks of a saved design the block
style of the current toolflow:
    jasper_upgrade_styles('/path/to/design.zcos')

Why: a block keeps the graphics.style it was created with. Blocks created
before the name label was taken from the block parameters
(displayedLabel=%s) have their name written into the style; editing the
name in the block dialog then never shows, as Scilab 2025.1 does not apply
a style returned by the block's 'set'. The style a block gets from its
interface function's 'define' is the current one, so each casper block gets
that style here; nothing else of the block (parameters, ports, position,
size, links) changes.

The design is read from and written back to fn, and fn is first copied to
fn + '.bak'. Close the design in Xcos first (and reopen it afterwards):
saving it from an Xcos window that still has the old version open would
write the old styles back.
*/
function [n] = jasper_upgrade_styles(fn)
    n = 0;
    if ~isfile(fn) then
        error(msprintf('jasper_upgrade_styles: %s does not exist', fn));
    end
    // (importXcosDiagram does not give the diagram to a function's scope)
    scs_m = xcosDiagramToScilab(fn);
    if length(scs_m.objs) == 0 then
        // never write an empty diagram over the design
        error(msprintf('jasper_upgrade_styles: no blocks read from %s, nothing written', fn));
    end
    [scs_m, n, skipped] = jasper_upgrade_styles_diagram(scs_m);
    if n == 0 then
        disp(msprintf('%s: all casper blocks already have the current style, nothing written', fn));
        return;
    end
    if ~copyfile(fn, fn + '.bak') then
        error(msprintf('jasper_upgrade_styles: cannot back up %s to %s.bak', fn, fn));
    end
    xcosDiagramToScilab(fn, scs_m);
    disp(msprintf('%s: %d casper block style(s) upgraded, backup in %s.bak', fn, n, fn));
    if size(skipped, '*') > 0 then
        disp('not upgraded (block not loaded in this toolflow): ' + strcat(unique(skipped), ', '));
    end
endfunction

/* upgrade the blocks of one (super block) diagram; returns the diagram, the
   number of blocks changed and the interface functions that could not be
   called (casper modules disabled in casper_modules.json) */
function [scs_m, n, skipped] = jasper_upgrade_styles_diagram(scs_m)
    n = 0;
    skipped = [];
    for i = 1:length(scs_m.objs)
        o = scs_m.objs(i);
        if typeof(o) <> 'Block' then
            continue;
        end
        // a super block: its own diagram
        if typeof(o.model.rpar) == 'diagram' then
            [sub, k, s] = jasper_upgrade_styles_diagram(o.model.rpar);
            o.model.rpar = sub;
            scs_m.objs(i) = o;
            n = n + k;
            skipped = [skipped, s];
            continue;
        end
        if get_block_type(o) == 'scilab-block' then
            continue;
        end
        // the style a new block of this kind gets
        if execstr('d = ' + o.gui + '(''define'');', 'errcatch') <> 0 then
            skipped = [skipped, o.gui];
            continue;
        end
        if o.graphics.style <> d.graphics.style then
            o.graphics.style = d.graphics.style;
            scs_m.objs(i) = o;
            n = n + 1;
        end
    end
endfunction
