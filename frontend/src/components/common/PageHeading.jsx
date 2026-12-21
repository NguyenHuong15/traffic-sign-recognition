export default function PageHeading({ id, icon: Icon, title, children, action }) {
  return (
    <header className="page-heading">
      <div className="page-heading-copy">
        {Icon && <span className="page-icon"><Icon size={26} aria-hidden="true"/></span>}
        <div>
          <h1 id={id}>{title}</h1>
          {children && <p className="lead">{children}</p>}
        </div>
      </div>
      {action}
    </header>
  );
}
