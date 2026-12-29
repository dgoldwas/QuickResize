# QuickResize Help

QuickResize makes photos, PDFs, and other pictures smaller, many at a time. This is the guide the app shows with **Help → QuickResize Help**, or **F1**.

# Start here

## Getting started

QuickResize resizes a whole list of pictures in one go and saves the results as new files. The files you add are never changed.

1. Drop photos, folders, or PDFs anywhere on the window, or choose **Browse files**.
2. Under **Fit inside**, choose a saved size or type a width and height in pixels.
3. Under **Format**, choose the kind of file you want, such as JPG.
4. Under **Save to**, choose a folder, or **Next to originals**.
5. Choose **Resize** at the bottom right. The button says how many images it will make.

When it is done, choose **Open folder** to see the new files.

The first time, QuickResize fits pictures inside 1600 × 1600 pixels and saves them as JPG in a folder called `QuickResize` in your Pictures folder. After that it remembers the size, format, and folder you used last.

Next: [Adding files](#adding-files), [Choosing a size](#choosing-a-size), or the [questions people ask most](#faq).

## Installing QuickResize

QuickResize runs on 64-bit Windows 10 or later. There are three downloads on the [releases page](https://github.com/dgoldwas/QuickResize/releases), and all three are the same app.

| Download | Best for | Your settings are kept in |
| --- | --- | --- |
| The file ending in `-Setup.exe` | Everyday use. It installs QuickResize and can update itself. | `%APPDATA%\QuickResize` |
| `QuickResize.exe` | One file you can carry and run without installing | The same folder as the file |
| The file ending in `-portable.zip` | Running without installing, with a faster start. Unzip it, then open `QuickResize.exe` in the folder. | The same folder as `QuickResize.exe` |

Windows may warn about an unrecognized app the first time, because QuickResize is not code-signed. Choose **More info**, then **Run anyway**.

### Removing it

Uninstall the installed copy in Windows, under **Settings → Apps**. Your settings stay in `%APPDATA%\QuickResize`; delete that folder too if you don't want them. To remove a portable copy, delete its files. Your pictures are not touched.

## Keyboard shortcuts

**Help → Keyboard shortcuts** shows the main ones in a small window.

| Keys | What they do |
| --- | --- |
| F1 | Open this help |
| Ctrl+O | Add files |
| Ctrl+Shift+O | Add a folder |
| Ctrl+Enter | Start resizing, or cancel it |
| Esc | Cancel resizing |
| Ctrl+Z | Undo a removal |
| Ctrl+, | Open Preferences |
| Alt+F4 | Close QuickResize |

### In the list

| Keys | What they do |
| --- | --- |
| Ctrl+A | Select everything |
| Delete or Backspace | Remove what is selected |
| Alt+Up, Alt+Down | Move what is selected |
| Enter | Choose pages for the selected PDF |

### In the saved sizes

| Keys | What they do |
| --- | --- |
| Up, Down | Move through the sizes |
| Enter | Use the size |
| F2 | Edit the size |
| Delete | Remove the size |
| Esc | Stop editing, or close the sizes |

### In this window

| Keys | What they do |
| --- | --- |
| Up, Down | Go through the topics while you are in the search box |
| Esc | Clear the search, then close the window |

# Questions

## Pictures and sizes

### Are my originals changed?

No. QuickResize saves new files and never writes over a file that is in the list. If the new file would have the same name as its original, `_resized` is added to the name.

### Will my pictures be cropped or stretched?

No. Each picture keeps its shape and is made just small enough to fit inside the width and height you choose. A 6000 × 4000 photo that has to fit inside 1600 × 1600 becomes 1600 × 1067.

### Can it make a small picture bigger?

No. A picture that already fits keeps its size, and the list shows **(kept)** next to it. It is still saved in the format you chose. PDF pages are the exception: they are drawn at the size you choose.

### Can I only change the format, without resizing?

Yes. Type a width and height larger than your pictures, such as 65500 × 65500, and choose the format. If the list has PDF pages, use a smaller size for those, because they are drawn as large as you ask.

### Why is the new file larger than the old one?

PNG, TIFF, and BMP files are often larger than the JPG or HEIC they came from. A high quality setting can do it too. Choose JPG or WEBP and move **Quality** down.

### Do the new files keep the date and place a photo was taken?

No. Camera details, dates, and locations are left out of the new files. Photos are turned the right way up, and most keep their color profile.

### What about animated GIFs and TIFFs with several pages?

Only the first picture is used.

## Saving and running

### Where did my files go?

Choose **Open folder** when it is done. The folder is shown under **Save to**. With **Next to originals**, each new file is in the same folder as the file it came from, and **Open folder** opens just one of those folders.

### Can it keep my folders the way they are?

Yes, with **Next to originals**. With **One folder**, everything goes into that folder, without subfolders.

### Why do I have two copies of the same picture?

The list stays after a batch is done, and **Resize** always does the whole list. If you add more files and run it again, the earlier ones are made again, with a number added to their names. Choose **Clear list** before you start on new files.

### Does QuickResize remember the list when I close it?

No. It remembers your settings, saved sizes, and window positions, but the list starts empty each time.

## The app and updates

### Are my pictures sent anywhere?

No. All the work happens on your computer. QuickResize only contacts GitHub, to look for a new version and to download one when you ask.

### How do I get a new version?

Choose **Help → Check for Updates…**. See [Updates](#updates).

### How do I move my settings to another computer?

Use **Export…** and **Import…** in Preferences. See [Preferences](#preferences).

### How do I report a problem or ask for something?

Choose **Help → Report a problem…**. It opens a new report on GitHub in your browser, with your QuickResize version, Windows version, and processor type filled in. You can read and change it all first, and nothing is sent until you submit it. You need a GitHub account.

# Using QuickResize

## Adding files

There are several ways to add files:

- Drop files or folders anywhere on the window.
- Choose **Add files** or **Add folder** above the list, or in the **File** menu.
- Drop files or folders on the QuickResize icon or a shortcut to it. If QuickResize is already open, they go to that window.

When you add a folder, the folders inside it are searched too. Files of other kinds in it are skipped. A file that is already in the list is not added twice.

When you add a PDF, QuickResize asks [which pages you want](#choosing-pdf-pages).

Windows limits how many files can be dropped on an icon at once. If you have hundreds, drop their folder instead, or drop the files on the window.

While pictures are being resized you can't add files in the window. Files dropped on the icon wait, and are added when the batch is done.

See [Supported files](#supported-files) for the kinds of files that work.

## Working with the list

Each row shows a small preview, the name, the kind of file, and its size now and after, such as `6000 × 4000 → 1600 × 1067`.

- **Select** rows with a click. Hold Ctrl or Shift to select several, or press Ctrl+A for all.
- **Remove** rows with **Remove**, the Delete key, or the × that appears when you point at a row. This only takes them off the list; the files stay where they are.
- **Clear all** empties the list.
- **Change the order** by dragging rows, with the arrow buttons above the list, or with Alt+Up and Alt+Down. You can move several selected rows together.
- **Undo** brings back what you just removed or cleared. It also undoes a change to a PDF's pages. It goes back one step, and only until you do something else, such as adding files.

These commands are also in the **Edit** menu.

The files are started from the top of the list. The order also decides which file keeps its name when two would have the same one.

## Choosing PDF pages

Each page you choose becomes its own picture. The page window opens when you add a PDF, with nothing selected.

- Click a page to select it, and click again to leave it out.
- Shift+click to select every page from the last one you clicked.
- Type pages such as `1-5, 8` and choose **Select range**. This replaces what was selected.
- **Select all** and **Clear** do what they say.

Then choose the **Use pages** button, which shows how many you selected. If you are adding the PDF, **Cancel** leaves it out.

Every page gets its own row, so you can remove one page and keep the rest. To choose again later, double-click one of the PDF's rows, select it and press Enter, or use **Edit → Choose PDF pages…**.

The new files are named after the PDF and the page, such as `document_page_001.jpg`.

## Choosing a size

**Fit inside** sets the largest width and height, in pixels. Each picture keeps its shape and is made to fit. Nothing is cropped, and nothing that already fits is enlarged. You can use any number from 1 to 65500.

For example, 1600 × 1600 makes the longest side of every large photo 1600 pixels, whether it is wide or tall.

### Saved sizes

The box under **Fit inside** opens your saved sizes. QuickResize starts with Large (3000), Screen (1920), Medium (1080), and Small (900).

- To use one, choose it.
- To save the size you typed, open the box and choose **Save** followed by the size. A name is optional.
- To add another, choose **Add size**. This is shown when the current size is already saved.
- To change or remove one, point at it and choose the pencil or the trash can.

You can save up to 50 sizes.

## Choosing a format

| Format | Good to know |
| --- | --- |
| JPG | Best for photos. Transparent areas become white. |
| PNG | Keeps every detail and transparency. Larger files. |
| WEBP | Small files that keep transparency. |
| TIFF | Keeps every detail, for print and archiving. Large files. |
| BMP | Not compressed, so very large. Transparent areas become white. |

JPG and WEBP have a **Quality** slider from 1 to 100. Higher looks better and makes larger files. It starts at 92.

## Choosing where to save

Under **Save to**, choose one of these:

- **One folder** puts every new file in the folder shown below it. Type a full path, or choose the folder button. The folder is made if it doesn't exist.
- **Next to originals** puts each new file in the same folder as the file it came from.

Under **If a file already exists**, choose what happens when the name is taken:

- **Keep both** adds a number to the new file's name, such as `photo_2.jpg`.
- **Replace it** writes over the file that is there. Files in the list are always safe, but any other file with that name is replaced and can't be brought back by QuickResize.

A file is only replaced once the new one is complete, so stopping halfway doesn't damage it.

## Resizing and results

Choose **Resize**, or press Ctrl+Enter. If the button is gray, a message above it says what is missing, such as a width or a folder.

Several pictures are done at the same time. The bar shows how far along it is, and each row says **Waiting**, **Working**, **Done**, or **Failed**. The settings can't be changed until it is finished.

**Cancel**, or Esc, stops after the pictures that are being worked on. The ones already saved are kept.

When it is done, a box shows how many images were saved, how much smaller they are, and how long it took.

- **Open folder** shows the new files.
- **Clear list** empties the list so you can start on something new.
- **Retry failed** is there if something went wrong. Each failed row says why. Fix the problem, then try only those again.

If you close QuickResize while it is working, it asks before it stops.

## Preferences

Open **Edit → Preferences…**, press Ctrl+, or choose the gear at the top right.

**Appearance** sets the theme (System, Light, or Dark) and the accent color. System follows Windows. You see each change right away. **OK** keeps it, and **Cancel** puts everything back.

**Back up** copies your settings to another computer:

- **Export…** saves your size, format, quality, folder, theme, and saved sizes to a file right away.
- **Import…** reads that file. It adds only the saved sizes you don't have yet, and uses the folder only if it exists on this computer. Choose **OK** to keep what was imported.

QuickResize also remembers where its windows were, how large they were, and whether they were maximized. If a window's monitor is gone, it opens on one you can see.

## Updates

**Help → Check for Updates…** looks for a new version now. QuickResize also looks by itself, shortly after it opens and every six hours. It doesn't interrupt you: when there is a new version, the menu item changes to **Update to** and the version number.

**If you installed QuickResize,** choose **Download and install**. You can keep working while it downloads. QuickResize then asks before it closes, Windows asks for permission, and the new version opens. The list of files is not kept, so finish what you are doing first, or choose **Later**. The menu then says **Install update** until you close QuickResize.

**If you use a portable copy,** choose **Open download page** and get the new version yourself. Replace `QuickResize.exe` with the new one, or unzip the new folder over the old one. Your settings are kept.

**Help → What's new** lists the changes in each version.

# Reference

## Supported files

| You can add | Notes |
| --- | --- |
| JPG, PNG, WEBP, BMP | |
| TIFF, GIF | Only the first picture in the file is used |
| HEIC, HEIF | Photos from iPhones and other phones |
| CRW, CR3 | Canon camera RAW files. Other RAW files are not supported. |
| PDF | You choose the pages. A PDF with a password can't be opened. |
| PSD | Photoshop files with 8 bits per channel, as one flat picture without layers |

New files can be JPG, PNG, WEBP, TIFF, or BMP.

Photoshop's PSB files can't be opened. QuickResize says so when you add one, and adds the other files. In Photoshop, save the picture as PSD with 8 bits per channel, and add that file instead.

Very large pictures, with more than about 178 million pixels, can't be opened either. That is about 13,000 × 13,000. Saving a larger PSB file as PSD doesn't help.

## Troubleshooting

### The Resize button is gray

Read the message above it. The width and height must be from 1 to 65500, and **One folder** needs a full folder path, such as `C:\Photos`. The button also waits while files are being added.

### Some of my files were not added

The line below the list says how many were skipped and why. See [Supported files](#supported-files). In a folder, files of other kinds are skipped without a message, except PSB files.

### A row says Failed

Point at the row to read the whole reason.

| Message | What to do |
| --- | --- |
| Not a readable image | The file may be damaged, or its name may not match what it is. Try opening it in another program. |
| The file no longer exists | It was moved, renamed, or deleted after you added it. Add it again. |
| You don't have permission to save | Choose another folder under **Save to**. |
| Another program is using it | Close the program that has the old file open, then choose **Retry failed**. |

### A PDF won't open

A PDF with a password can't be opened. Save a copy without the password first. Otherwise the file may be damaged.

### QuickResize couldn't check for updates

Check your internet connection and try again. If GitHub is limiting how often your computer can ask, wait an hour. You can always get the newest version from the [releases page](https://github.com/dgoldwas/QuickResize/releases).

### An update didn't install

Windows asks for permission first. If you chose **No**, the old version opens again. Choose **Help → Check for Updates…** to try again.

### My settings are not remembered

A portable copy saves its settings in its own folder. If that folder can't be written to, the settings last only until you close QuickResize. Move it to a folder of your own.

### Something else is wrong

Choose **Help → Report a problem…** and describe what happened.
