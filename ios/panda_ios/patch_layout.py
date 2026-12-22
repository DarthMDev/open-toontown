"""Update the legacy iPhone renderer to follow UIKit scene/drawable dimensions."""
from pathlib import Path


def apply(root):
    root = Path(root) / 'panda/src/iphonedisplay'
    def edit(name, change):
        path = root / name
        old = path.read_text()
        new = change(old)
        if new != old:
            path.write_text(new)

    edit('iPhoneGraphicsPipe.mm', lambda s: s.replace(
        '  [ _window addSubview:_view_controller.view ];',
        '  _window.rootViewController = _view_controller;'))
    edit('iPhoneGraphicsWindow.mm', lambda s: s.replace(
        '    container.backgroundColor = [UIColor blackColor];',
        '    container.backgroundColor = [UIColor blackColor];\n'
        '    container.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;\n'
        '    _gl_view.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;'
        ) if 'container.autoresizingMask' not in s else s)
    edit('eaglView.h', lambda s: s.replace('- (void)presentView;',
        '- (void)presentView;\n- (GLint)drawableWidth;\n- (GLint)drawableHeight;')
        if '- (GLint)drawableWidth' not in s else s)
    edit('eaglView.mm', lambda s: s.replace('- (void)presentView {',
        '- (GLint)drawableWidth { return backingWidth; }\n'
        '- (GLint)drawableHeight { return backingHeight; }\n\n- (void)presentView {')
        if '- (GLint)drawableWidth' not in s else s)
    edit('iPhoneGraphicsWindow.mm', lambda s: s.replace(
        'bounds.size.width * [_gl_view contentScaleFactor], bounds.size.height * [_gl_view contentScaleFactor]',
        '[_gl_view drawableWidth], [_gl_view drawableHeight]'))
    edit('viewController.mm', lambda s: s.replace('@implementation ControllerDemoViewController',
        '@implementation ControllerDemoViewController\n'
        '- (void)viewDidLayoutSubviews {\n'
        '  [super viewDidLayoutSubviews];\n'
        '  for (UIView *child in self.view.subviews) {\n'
        '    if (!CGRectEqualToRect(child.frame, self.view.bounds)) {\n'
        '      child.frame = self.view.bounds;\n'
        '      [child setNeedsLayout];\n'
        '      [child layoutIfNeeded];\n'
        '    }\n'
        '  }\n'
        '  _pipe->rotate_windows();\n'
        '}\n') if '- (void)viewDidLayoutSubviews' not in s else s)
