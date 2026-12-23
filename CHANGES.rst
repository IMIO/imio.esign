Changelog
=========

1.1.3 (unreleased)
------------------

- In the `Files` column of the `@@parapheo` view and in the recreate session form,
  group files by context: the context is displayed once above its numbered files
  instead of being repeated for every file.
  Added `SessionFilesMixin.group_files_by_context` and
  `SessionFilesMixin.get_context_link`, `SessionFilesMixin.get_file_link` only
  returns the link to the file now.
  [gbastien]


1.1.2 (2026-12-10)
------------------

- In `utils.add_files_to_session`, reuse the session used for the previous file
  if it is still a draft that may receive the file instead of calling
  `utils.discriminate_sessions` (that walks every sessions) for every file,
  sessions are discriminated again when the session is full.
  Added `utils.session_may_receive` to check the session limits without
  changing the session, the session is marked `draft_full`
  by `utils.add_files_to_session` once a file makes it reach the limits and by
  `utils.discriminate_sessions` when it can not receive the files.
  [gbastien]
- Added parameter `annex` to `utils.get_filesize` so the annex is not looked up
  again when it is already available, used by `utils.add_files_to_session` that
  was getting every annex twice from the catalog.
  [gbastien]
- In `utils.add_files_to_session`, a file that is not found is skipped (and logged)
  instead of failing with an `AttributeError` (and possibly creating an empty session).
  [gbastien]


1.1.1 (2026-12-08)
------------------

- A session that is live in Paraphéo (`utils.LIVE_SESSION_STATES`: `sent`, `to_sign`,
  `signed`, `returned`) may only be deleted or have files removed from it by a `Manager`,
  see `utils.may_remove_session_files`. This is only done in the application, the files
  could then be added to another session, be signed twice in Paraphéo and be overwritten
  by the wrong version when returned. The delete button of the sessions listing and the
  `remove-from-esign-session` and `remove-item-from-esign-session` actions are not available,
  calling the views raises `Unauthorized` (PARAF-587).
  [gbastien]


1.1.0 (2026-12-04)
------------------

- `pdftotext` is killed after 15 seconds (`acroform.PDFTOTEXT_TIMEOUT`):
  a malformed pdf could make it hang and block the thread.
  When the text of a file cannot be extracted (pdftotext not runnable, timeout, corrupt file...), the error is logged
  with its traceback and an error portal message asks the user to report it to the service provider.
  [sgeulette]
- Fixed `events.on_categorized_annex_updated` that updated the size of every session
  of the annex container when the size of an annex changed, only the size of the session
  holding the annex is updated now.
  [gbastien]
- Added acroform signature and seal tags validation (PARAF-503).
  [chris-adam]
- Acroform tags (PARAF-503):
  the tags found in a file are stored with its md5 in the `imio.esign` annotation of the file
  (`acroform_tags`), updated when the annex is modified (file only read again if its md5 changed),
  errors are computed from these tags against the signers and seal.
  The `esign-acroform-errors` viewlet uses the stored tags, is only displayed to users able
  to see the session info viewlet (`AcroformErrorsViewlet.session_info_viewlet_class`),
  uses the portal message markup of the running Plone version and lists
  `error: link to the file`, telling that the session can not be created in Parapheo.
  When a session can not be sent, one error message is displayed by file, the file being
  located by its position in the session, its container title
  (`ExternalSessionCreateView.get_container_title`, may be overridden) and its title.
  `@@external-esign-session-create` refuses a session that is not a draft anymore (`views.DRAFT_STATES`),
  it is neither checked nor sent again. The send icon of the sessions table is disabled once clicked,
  so a double click does not send the session twice.
  The tags found are only displayed for annexes to sign (when created, set to sign or modified),
  the file of other annexes is not read anymore. For annexes to sign that are not in a session yet,
  this may be disabled with the new `check_annexes_tags_outside_session` setting (enabled by default,
  upgrade step to 1004) when a lot of annexes to sign are added at once, annexes in a session
  are always checked. Files generated from a template are not checked, they are recognized
  by the `conv_from_uid` attribute (set before the creation events, like
  `collective.documentgenerator` `convert_and_save_file` does), the `documentgenerator`
  annotation or the published document-generation view.
  `@@session-annotation-info` only renders `uid`/`context_uid` as links.
  [gbastien]
- Stored the acroform tags on the file instead of the session, displayed by `@@session-annotation-info` (PARAF-503).
  [chris-adam]
- `AcroformErrorsViewlet.errors` gets the sessions of a container from the `c_uids` and `uids`
  annotation indexes instead of `get_sessions_for`, that scans and copies all the sessions at each view.
  [sgeulette]
- Added `check_generated_annexes_tags` setting (disabled by default, upgrade step to 1004):
  when enabled, the acroform tags of an annex generated from a template are also displayed
  when it is added, set to sign or modified.
  [sgeulette]
- Added `AcroformErrorsViewlet.file_url`, the url of the link to a file in error, to be overridden
  (by default the file view, None to display only the file title).
  [sgeulette]
- Acroform tags all or nothing, a tag unclosed or wrapped over lines is malformed (PARAF-503).
  [chris-adam]

1.0.6 (2026-11-26)
------------------

- Discriminators must be a tuple of strings, this is checked by `utils.check_discriminators`
  in `add_files_to_session`, `create_session` and `discriminate_sessions` that raise a
  `TypeError` otherwise. Discriminators are compared as sets so a string was compared as
  a set of characters and different strings made of the same characters (like UIDs) were
  added to the same session. `ISignable.get_discriminators` must return a tuple.
  Added `utils.get_session_discriminators` to get discriminators stored on a session
  as a tuple, sessions created before may store a list or a string.
  [gbastien]

1.0.5 (2026-11-19)
------------------

- Added setting to enforce signers order (PARAF-527).
  [chris-adam]
- The signers order (`imio.esign.signers` vocabulary) holds held position UIDs instead of userids,
  `SignableAdapter.sort_signers` matches signers on the userids of the persons of these held
  positions, see `SignableAdapter.get_signers_order_userids` (PARAF-527).
  [gbastien]
- When the signers order is enforced, the `Signers` column header of the sessions
  table (`@@parapheo`) is `Signers (signing order)` with a help icon explaining
  that the signing order may be different from the order of the signers
  on the document (PARAF-527).
  [gbastien]
- When the signers order is enforced, the `Signers` label of the session info
  viewlet displayed on an element is also `Signers (signing order)` with the same
  help icon as the `Signers` column of the sessions table, see `table.signers_label`
  and `table.signers_order_help_icon` (PARAF-527).
  [gbastien]

1.0.4 (2026-11-16)
------------------

- Updated `plone.restapi: Use REST API` permission roles.
  [sgeulette]

1.0.3 (2026-09-14)
------------------

- Do not let `Recreate session` when it is `sent` or `signed`.
  [gbastien]
- Formalised the sent filename generation in `ISignable.get_filename` (PARAF-550).
  [chris-adam]

1.0.2 (2026-08-24)
------------------

- Added `RecreateSessionView.get_create_session_custom_data` to compute
  `create_session_custom_data` using first element of old session.
  Moreover, `Recreate session` action is hidden when session is `to_sign`.
  [gbastien]
- Added a default implementation for the `ISignable` adapter so all relevant
  methods have a default implementation. Overrides should inherit from it.
  [gbastien]
- More accurate translation for `sent` state `(?)` tooltip.
  [gbastien]

1.0.1 (2026-08-20)
------------------

- Add a final `.` at end of help title message displayed when hovering the
  `Signed/Not signed` icon in the UI.
  [gbastien]
- Improved file ordering in session.
  [chris-adam]
- Displayed who refused a session and his comment in the state help tooltip (PARAF-457).
  [chris-adam]

1.0.0 (2026-08-14)
------------------

- Avoided error when deleting site.
  [sgeulette]
- Improved ExternalSessionFeedback audit.
  [chris-adam]
- When a session status is received as completed, mark each signer as signed.
  [sgeulette]
- Added action RecreateSession (PARAF-420).
  [chris-adam]
- Handled return code 60: external session deleted
  [sgeulette]
- Displayed special characters and dates correctly in session annotation info view (PARAF-508).
  [chris-adam]

1.0b10 (2026-06-18)
-------------------

- Fixed session size computation when an annex is deleted.
  [gbastien]
- In `@@session-annotation-info` display `UID` next to link to element.
  [gbastien]
- Display annex description in `@@parapheo` quick look column.
  Added parameter `session_id` to `SessionFilesView.__call__` to avoid having to
  get it from the `request`, we receive it directly as integer.
  [gbastien]
- Added red/green icon next to signers to show if not signed or signed.
  In info viewlet, display `signed` in green.
  [gbastien]

1.0b9 (2026-06-02)
------------------

- Added session info size on quick look.
  [chris-adam, sgeulette]
- Added "Open Paraphéo" button on sessions listing view.
  [chris-adam]
- Added parameter to define session files number limit
  [sgeulette]

1.0b8 (2026-05-08)
------------------

- Set registry parapheo_url following is_test_url.
  [sgeulette]
- Override `check_permission` method to `ExternalSessionFeedbackPost` service
  to ignore `UseRESTAPI` permission and only check the validity of the authentication token.
  [chris-adam]

1.0b7 (2026-04-02)
------------------

- Adapted `SessionsListingView.get_sessions` to not modify the annotation
  causing a DB write at each access to `@@parapheo`.
  [gbastien]

1.0b6 (2026-04-01)
------------------

- Use existing `utils.get_session_info` instead
  `FilesBelongingToAGivenSession.get_session` to get the session in
  `files-belonging-to-a-given-session` adapter.
  [gbastien]
- Fixed table rendering when a user signed causing `UnicodeDecodeError`.
  [gbastien]

1.0b5 (2026-04-01)
------------------

- Avoid `UnicodeDecodeError` in `SignersColumn` if signers
  contain mixed encoding values.
  [gbastien]

1.0b4 (2026-03-27)
------------------

- Renamed imio.esign config functions.
  [cadam]
- Highlight `draft` session in table view and viewlet, use `Id` as
  column header instead `identifier` so it is more narrow and
  make `sessions` view columns sortable.
  [gbastien]

1.0b3 (2026-03-26)
------------------

- In sessions annotation, use a `PersistentMapping` instead a `dict` to store
  `signers` informations as the `status` will be updated.
  [gbastien]

1.0b2 (2026-03-26)
------------------

- Redo release.
  [gbastien]

1.0b1 (2026-03-26)
------------------

- Disable sorting on checkbox column of `@@signing-users-csv`.
  [gbastien]
- Added SessionAnnotationInfoView.
  [chris-adam,sgeulette]
- Open the `@@session-annotation-info` in an overlay.
  [gbastien]
- Fixed audit message when firing action remove context
  [chris-adam]

1.0a4 (2026-03-24)
------------------

- Redirect to `HTTP_REFERER` instead context's url after
  `add/remove/remove item` actions.
  [gbastien]
- Added `odd/even` class on `<li>` of the files `collapsible` on sessions view.
  [gbastien]
- Added separated fingerpointing log.
  [chris-adam]

1.0a3 (2026-03-20)
------------------

- Replaced external_session_link p by span.
  [sgeulette]
- Switched basic auth to jwt.
  [chris-adam]
- Added files size session discriminator
  [chris-adam, sgeulette]
- Added title attribute on session state for better description
  [chris-adam]
- Raise Unauthorized if accessing @@parapheo and not available
  [gbastien]
- Added action to remove a single item from session.
  [chris-adam]
- Improved signing-users-csv template to include emails sending information.
  [chris-adam, sgeulette]
- Used API_ROOT_URL env variable
  [sgeulette]
- Style sessions state-column to display a question circle.
  [gbastien]
- Avoided duplicated filenames and kept files ordering in session.
  [sgeulette]
- Added seal column on @@parapheo.
  [chris-adam]
- Added external watchers for esign sessions.
  [chris-adam, sgeulette]
- Added possibility to have elements of the same context to belong to different sessions.
  [chris-adam]
- Manage file added again to same session, data is updated.
  [gbastien]
- Configured the `@@remove-from-esign-session` the same way as `@@remove-item-from-esign-session`
  so relying on an `available` method to show it only if a context is in a session.
  [gbastien]
- Fixed faceted viewlet broken because sessions format changed from list to OrderedDict.
  [gbastien]
- Turned file info in session annotation from `dict` to `PersistentMapping`.
  Entire annotation structure is now persistent, remove `_p_changed`.
  [gbastien]
- Use `@CachedProperty` for `FacetedSessionInfoViewlet.sessions` and `ItemSessionInfoViewlet.sessions`.
  [gbastien]
- Files added to session are inserted alongside other files from the same context, ordered by position.
  [chris-adam]

1.0a2 (2026-02-06)
------------------

- Removed `python_requires=">=3.7"` from `setup.py`.
  [gbastien]

1.0a1 (2026-02-06)
------------------

- Initial release.
  [sgeulette, gbastien, aduchene, cadam]
